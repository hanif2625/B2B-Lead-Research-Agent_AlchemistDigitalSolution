
// "use client" enables browser-side React functionality.
"use client";

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { ApiError, api, errorMessage } from "./api";
import type {
  AnalyzeRequest,
  Channel,
  EditableMessage,
  JobSnapshot,
  LeadAnalysis,
  LeadRecord,
  OutreachPackage,
} from "./types";

const STORAGE_KEY = "agent-studio:leads:v1";

type Action =
  | { type: "hydrate"; leads: LeadRecord[] }
  | { type: "add"; leads: LeadRecord[] }
  | { type: "job"; key: string; snap: JobSnapshot }
  | { type: "job_error"; key: string; error: string }
  | { type: "message"; key: string; channel: Channel; patch: Partial<EditableMessage> }
  | { type: "remove"; key: string }
  | { type: "clear" };

export function messagesFromPackage(
  p?: OutreachPackage | null,
): Partial<Record<Channel, EditableMessage>> {
  if (!p) return {};

  return {
    email: p.primary_email,
    follow_up_email: p.follow_up_email,
    linkedin_dm: p.linkedin_message,
  };
}

function blankMessage(channel: Channel): EditableMessage {
  return {
    status: "pending_approval",
    channel,
    body: "",
    call_to_action: "",
    personalization_hooks: [],
  };
}

function reducer(state: LeadRecord[], action: Action): LeadRecord[] {
  switch (action.type) {
    case "hydrate":
      return action.leads;

    case "add":
      return [...action.leads, ...state];

    case "clear":
      return [];

    case "remove":
      return state.filter((l) => l.key !== action.key);

    case "job_error":
      return state.map((l) =>
        l.key === action.key
          ? { ...l, status: "failed", error: action.error }
          : l,
      );

    case "job":
      return state.map((l) => {
        if (l.key !== action.key) return l;

        const { snap } = action;
        const next: LeadRecord = {
          ...l,
          status: snap.status,
          events: snap.events,
        };

        if (snap.status === "completed" && snap.result && !l.analysis) {
          const a: LeadAnalysis = snap.result;

          next.analysis = a;
          next.companyName = a.company_name || l.companyName;
          next.website = a.website ?? l.website;
          next.messages = messagesFromPackage(a.outreach);
        }

        if (snap.status === "failed") {
          next.error = snap.error ?? "Run failed";
        }

        return next;
      });

    case "message":
      return state.map((l) => {
        if (l.key !== action.key) return l;

        const existing =
          l.messages[action.channel] ?? blankMessage(action.channel);

        return {
          ...l,
          messages: {
            ...l.messages,
            [action.channel]: {
              ...existing,
              ...action.patch,
            },
          },
        };
      });

    default:
      return state;
  }
}

export interface StudioApi {
  leads: LeadRecord[];
  hydrated: boolean;
  submit: (reqs: AnalyzeRequest[]) => Promise<string[]>;
  retry: (key: string) => Promise<void>;
  remove: (key: string) => void;
  clearAll: () => void;
  editMessage: (
    key: string,
    channel: Channel,
    fields: { subject?: string | null; body?: string },
  ) => void;
  saveMessage: (key: string, channel: Channel) => Promise<void>;
  approve: (key: string, channel: Channel) => Promise<void>;
  reject: (key: string, channel: Channel, reason?: string) => Promise<void>;
  regenerate: (
    key: string,
    channel: Channel,
    instruction: string,
  ) => Promise<void>;
}

export function useStudio(): StudioApi {
  const [leads, dispatch] = useReducer(reducer, [] as LeadRecord[]);
  const [hydrated, setHydrated] = useState(false);

  const leadsRef = useRef<LeadRecord[]>(leads);
  leadsRef.current = leads;

  // Load saved session
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);

      if (raw) {
        dispatch({
          type: "hydrate",
          leads: JSON.parse(raw) as LeadRecord[],
        });
      }
    } catch {
      /* corrupted storage: start clean */
    }

    setHydrated(true);
  }, []);

  // Save session (strip transient flags)
  useEffect(() => {
    if (!hydrated) return;

    try {
      const clean = leads.map((l) => ({
        ...l,
        messages: Object.fromEntries(
          Object.entries(l.messages).map(([ch, m]) => [
            ch,
            m ? { ...m, busy: false } : m,
          ]),
        ),
      }));

      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(clean));
    } catch {
      /* quota exceeded or storage disabled */
    }
  }, [leads, hydrated]);

  // Poll active jobs
  useEffect(() => {
    if (!hydrated) return;

    const tick = async () => {
      const active = leadsRef.current.filter(
        (l) => l.status === "queued" || l.status === "running",
      );

      await Promise.all(
        active.map(async (l) => {
          try {
            const snap = await api.getJob(l.jobId);
            dispatch({ type: "job", key: l.key, snap });
          } catch (e) {
            if (e instanceof ApiError && e.status === 404) {
              dispatch({
                type: "job_error",
                key: l.key,
                error:
                  "Job no longer exists on the server (restarted?). Re-run it.",
              });
            }
          }
        }),
      );
    };

    const id = window.setInterval(() => void tick(), 1500);

    return () => window.clearInterval(id);
  }, [hydrated]);

  const submit = useCallback(
    async (reqs: AnalyzeRequest[]): Promise<string[]> => {
      const accepted =
        reqs.length === 1
          ? [await api.submitJob(reqs[0])]
          : (await api.submitBatch(reqs)).jobs;

      const now = new Date().toISOString();

      const records: LeadRecord[] = accepted.map((a, i) => ({
        key: a.job_id,
        jobId: a.job_id,
        request: reqs[i],
        companyName: reqs[i].company_name,
        website: reqs[i].website ?? null,
        createdAt: now,
        status: "queued",
        events: [],
        messages: {},
      }));

      dispatch({ type: "add", leads: records });

      return records.map((r) => r.key);
    },
    [],
  );

  const retry = useCallback(
    async (key: string) => {
      const lead = leadsRef.current.find((l) => l.key === key);
      if (!lead) return;

      await submit([lead.request]);
      dispatch({ type: "remove", key });
    },
    [submit],
  );

  const patch = (
    key: string,
    channel: Channel,
    p: Partial<EditableMessage>,
  ) => dispatch({ type: "message", key, channel, patch: p });

  const getMsg = (
    key: string,
    channel: Channel,
  ): EditableMessage | undefined =>
    leadsRef.current.find((l) => l.key === key)?.messages[channel];

  const editMessage = useCallback(
    (
      key: string,
      channel: Channel,
      fields: { subject?: string | null; body?: string },
    ) => {
      patch(key, channel, {
        ...fields,
        dirty: true,
        status: "pending_approval",
        rejection_reason: null,
        error: undefined,
      });
    },
    [],
  );

  const saveMessage = useCallback(async (key: string, channel: Channel) => {
    const m = getMsg(key, channel);

    if (!m || !m.dirty) return;

    if (!m.id) {
      patch(key, channel, { dirty: false });
      return;
    }

    patch(key, channel, { busy: true, error: undefined });

    try {
      await api.editOutreach(m.id, {
        subject: m.subject ?? null,
        body: m.body,
      });

      patch(key, channel, { busy: false, dirty: false });
    } catch (e) {
      patch(key, channel, {
        busy: false,
        error: errorMessage(e),
      });
    }
  }, []);

  const approve = useCallback(async (key: string, channel: Channel) => {
    const m = getMsg(key, channel);

    if (!m || !m.body.trim()) return;

    patch(key, channel, { busy: true, error: undefined });

    try {
      if (m.id) {
        if (m.dirty) {
          await api.editOutreach(m.id, {
            subject: m.subject ?? null,
            body: m.body,
          });
        }

        await api.approveOutreach(m.id);
      }

      patch(key, channel, {
        status: "approved",
        rejection_reason: null,
        dirty: false,
        busy: false,
      });
    } catch (e) {
      patch(key, channel, {
        busy: false,
        error: errorMessage(e),
      });
    }
  }, []);

  const reject = useCallback(
    async (key: string, channel: Channel, reason?: string) => {
      const m = getMsg(key, channel);

      if (!m) return;

      patch(key, channel, { busy: true, error: undefined });

      try {
        if (m.id) {
          await api.rejectOutreach(m.id, reason);
        }

        patch(key, channel, {
          status: "rejected",
          rejection_reason: reason ?? null,
          busy: false,
        });
      } catch (e) {
        patch(key, channel, {
          busy: false,
          error: errorMessage(e),
        });
      }
    },
    [],
  );

  const regenerate = useCallback(
    async (key: string, channel: Channel, instruction: string) => {
      const lead = leadsRef.current.find((l) => l.key === key);

      if (!lead || !lead.analysis) return;

      const m = lead.messages[channel];

      patch(key, channel, { busy: true, error: undefined });

      try {
        const msg = await api.regenerate({
          research: lead.analysis.research,
          icp_score: lead.analysis.icp_score,
          channel,
          instruction,
          current_message: m
            ? { subject: m.subject ?? null, body: m.body }
            : null,
          icp: lead.request.icp ?? null,
          icp_id: lead.request.icp_id ?? null,
          sender: lead.request.sender ?? null,
          lead_id: lead.analysis.lead_id ?? null,
          run_id: lead.analysis.run_id ?? null,
          message_id: m?.id ?? null,
        });

        patch(key, channel, {
          id: msg.id ?? m?.id ?? null,
          subject: msg.subject ?? null,
          body: msg.body,
          call_to_action: msg.call_to_action,
          personalization_hooks: msg.personalization_hooks,
          status: "pending_approval",
          rejection_reason: null,
          dirty: false,
          busy: false,
        });
      } catch (e) {
        patch(key, channel, {
          busy: false,
          error: errorMessage(e),
        });
      }
    },
    [],
  );

  const remove = useCallback(
    (key: string) => dispatch({ type: "remove", key }),
    [],
  );

  const clearAll = useCallback(
    () => dispatch({ type: "clear" }),
    [],
  );

  return {
    leads,
    hydrated,
    submit,
    retry,
    remove,
    clearAll,
    editMessage,
    saveMessage,
    approve,
    reject,
    regenerate,
  };
}
