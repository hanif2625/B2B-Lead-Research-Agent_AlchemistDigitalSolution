
"use client";

import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { csvToBatch, type BatchItem } from "@/lib/csv";
import { hostFromUrl, nameFromUrl } from "@/lib/format";
import type {
  AnalyzeRequest,
  HealthInfo,
  ICPCriteria,
  ICPProfile,
  SenderProfile,
} from "@/lib/types";
import IcpEditor, { EMPTY_ICP } from "./IcpEditor";
import { cx, Field, Spinner } from "./ui";

const MAX_BATCH = 5;
const SENDER_KEY = "agent-studio:sender:v1";

type Mode = "single" | "batch";
type IcpSource = "server" | "custom" | string;

type SenderWithEmail = SenderProfile & {
  email?: string;
};

const DEFAULT_SENDER: SenderWithEmail = {
  name: "Muhammad Hanif",
  company: "Website Developer & Tool Creator",
  email: "hanifmazari5@gmail.com",
  value_proposition:
    "We help businesses grow with professional websites, WordPress development, e-commerce solutions, and custom web tools.",
  offer: "Free initial consultation and website requirements assessment.",
};

export default function StudioForm(props: {
  health: HealthInfo | null;
  onSubmit: (reqs: AnalyzeRequest[]) => Promise<void>;
}) {
  const [mode, setMode] = useState<Mode>("single");
  const [url, setUrl] = useState("");
  const [name, setName] = useState("");
  const [batch, setBatch] = useState<BatchItem[]>([]);
  const [batchNotes, setBatchNotes] = useState<string[]>([]);
  const [csvText, setCsvText] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);

  const [icps, setIcps] = useState<ICPProfile[]>([]);
  const [icpNote, setIcpNote] = useState("");
  const [icpSource, setIcpSource] = useState<IcpSource>("server");
  const [customIcp, setCustomIcp] = useState<ICPCriteria>(EMPTY_ICP);
  const [genOutreach, setGenOutreach] = useState(true);

  const [showSender, setShowSender] = useState(false);
  const [sender, setSender] = useState<SenderWithEmail>(DEFAULT_SENDER);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(SENDER_KEY);

      if (raw) {
        const saved = JSON.parse(raw) as Partial<SenderWithEmail>;
        setSender({
          ...DEFAULT_SENDER,
          ...saved,
        });
      }
    } catch {
      // Ignore invalid browser storage.
    }
  }, []);

  useEffect(() => {
    if (!props.health?.supabase_configured) {
      setIcps([]);
      setIcpNote(
        "Saved ICPs need Supabase. Using the server's built-in default or a custom ICP."
      );
      return;
    }

    api.listIcps()
      .then((rows) => {
        setIcps(rows);
        setIcpNote("");
      })
      .catch((e) => setIcpNote(errorMessage(e)));
  }, [props.health?.supabase_configured]);

  const saveSender = () => {
    setError("");
    setSavedMsg("");

    if (
      !sender.name.trim() ||
      !sender.company.trim() ||
      !sender.value_proposition.trim()
    ) {
      setError(
        "Please enter your name, company, and value proposition."
      );
      return;
    }

    if (
      sender.email?.trim() &&
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(sender.email.trim())
    ) {
      setError("Please enter a valid email address.");
      return;
    }

    try {
      const cleaned: SenderWithEmail = {
        name: sender.name.trim(),
        company: sender.company.trim(),
        email: sender.email?.trim() || "",
        value_proposition: sender.value_proposition.trim(),
        offer: sender.offer?.trim() || "",
      };

      window.localStorage.setItem(
        SENDER_KEY,
        JSON.stringify(cleaned)
      );

      setSender(cleaned);
      setSavedMsg("Sender identity saved successfully.");
    } catch {
      setError("Could not save sender identity in this browser.");
    }
  };

  const senderUsed = (): SenderProfile | null => {
    if (
      !sender.name.trim() ||
      !sender.company.trim() ||
      !sender.value_proposition.trim()
    ) {
      return null;
    }

    const profile: SenderWithEmail = {
      ...sender,
      email: sender.email?.trim() || "",
      offer: sender.offer?.trim() || "",
    };

    window.localStorage.setItem(
      SENDER_KEY,
      JSON.stringify(profile)
    );

    return profile as SenderProfile;
  };

  const base = (): Omit<AnalyzeRequest, "company_name" | "website"> => ({
    icp: icpSource === "custom" ? customIcp : null,
    icp_id:
      icpSource !== "server" && icpSource !== "custom"
        ? icpSource
        : null,
    generate_outreach: genOutreach,
    sender: senderUsed(),
  });

  const onFile = async (file: File | undefined) => {
    if (!file) return;

    const text = await file.text();
    setCsvText(text);
    parse(text);
  };

  const parse = (text: string) => {
    const result = csvToBatch(text, MAX_BATCH);

    setBatch(result.items);
    setBatchNotes([
      ...result.errors,
      ...(result.truncated
        ? [`Only the first ${MAX_BATCH} companies will be processed.`]
        : []),
    ]);
  };

  const submit = async () => {
    setError("");
    setSavedMsg("");

    let reqs: AnalyzeRequest[] = [];

    if (mode === "single") {
      const website = url.trim();
      const company = name.trim() || nameFromUrl(website);

      if (!company) {
        return setError("Enter a company URL or a company name.");
      }

      if (website && !hostFromUrl(website)) {
        return setError("That URL doesn't look valid.");
      }

      reqs = [
        {
          ...base(),
          company_name: company,
          website: website || null,
        },
      ];
    } else {
      if (batch.length === 0) {
        return setError(
          "Upload or paste a CSV with at least one company."
        );
      }

      reqs = batch.map((item) => ({
        ...base(),
        company_name: item.company_name,
        website: item.website ?? null,
      }));
    }

    setBusy(true);

    try {
      await props.onSubmit(reqs);

      if (mode === "single") {
        setUrl("");
        setName("");
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const saveIcp = async () => {
    setError("");

    try {
      const saved = await api.createIcp(customIcp);

      setIcps((previous) => [saved, ...previous]);

      if (saved.id) {
        setIcpSource(saved.id);
      }

      setSavedMsg("ICP saved.");
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  return (
    <div className="card p-4 sm:p-5">
      <div className="mb-4 flex gap-1 rounded-xl bg-black/30 p-1">
        {(["single", "batch"] as Mode[]).map((item) => (
          <button
            key={item}
            onClick={() => setMode(item)}
            className={cx(
              "flex-1 rounded-lg px-3 py-1.5 text-sm font-medium transition",
              mode === item
                ? "bg-accent text-white"
                : "text-zinc-400 hover:text-zinc-200"
            )}
          >
            {item === "single" ? "Single company" : "CSV batch"}
          </button>
        ))}
      </div>

      {mode === "single" ? (
        <div className="space-y-3">
          <Field label="Company URL">
            <input
              className="input"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="stripe.com"
              inputMode="url"
            />
          </Field>

          <Field label="Company name (optional)">
            <input
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={nameFromUrl(url) || "Derived from URL"}
            />
          </Field>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-xs text-zinc-500">
            CSV with header{" "}
            <code className="text-zinc-300">
              company_name,website
            </code>{" "}
            — max {MAX_BATCH} companies.
          </p>

          <div className="flex gap-2">
            <input
              ref={fileRef}
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) =>
                void onFile(e.target.files?.[0])
              }
            />

            <button
              className="btn-ghost"
              onClick={() => fileRef.current?.click()}
            >
              Upload CSV
            </button>

            <a
              className="btn-ghost"
              href={`data:text/csv;charset=utf-8,${encodeURIComponent(
                "company_name,website\r\n"
              )}`}
              download="companies_template.csv"
            >
              Template
            </a>
          </div>

          <textarea
            className="input min-h-[90px] font-mono text-xs"
            value={csvText}
            placeholder={"company_name,website\n..."}
            onChange={(e) => {
              setCsvText(e.target.value);
              parse(e.target.value);
            }}
          />

          {batch.length > 0 && (
            <ul className="divide-y divide-white/5 rounded-xl border border-white/10 text-sm">
              {batch.map((item, index) => (
                <li
                  key={`${item.company_name}-${index}`}
                  className="flex justify-between gap-3 px-3 py-1.5"
                >
                  <span className="truncate text-zinc-200">
                    {item.company_name}
                  </span>
                  <span className="truncate text-zinc-500">
                    {item.website ?? "—"}
                  </span>
                </li>
              ))}
            </ul>
          )}

          {batchNotes.map((note) => (
            <p key={note} className="text-xs text-amber-300">
              {note}
            </p>
          ))}
        </div>
      )}

      <div className="mt-4 space-y-3 border-t border-white/10 pt-4">
        <Field label="Ideal customer profile">
          <select
            className="input"
            value={icpSource}
            onChange={(e) => setIcpSource(e.target.value)}
          >
            <option value="server">Server default ICP</option>

            {icps.map((icp) =>
              icp.id ? (
                <option key={icp.id} value={icp.id}>
                  {icp.name}
                  {icp.is_default ? " (default)" : ""}
                </option>
              ) : null
            )}

            <option value="custom">Custom ICP…</option>
          </select>
        </Field>

        {icpNote && (
          <p className="text-xs text-zinc-500">{icpNote}</p>
        )}

        {icpSource === "custom" && (
          <>
            <IcpEditor
              icp={customIcp}
              onChange={setCustomIcp}
            />

            {props.health?.supabase_configured && (
              <button
                className="btn-ghost w-full"
                onClick={() => void saveIcp()}
              >
                Save this ICP
              </button>
            )}
          </>
        )}

        <label className="flex cursor-pointer items-center gap-2 text-sm text-zinc-300">
          <input
            type="checkbox"
            checked={genOutreach}
            onChange={(e) => setGenOutreach(e.target.checked)}
            className="h-4 w-4 accent-violet-500"
          />
          Draft outreach for qualified leads
        </label>

        <button
          className="text-xs text-accent-soft hover:underline"
          onClick={() => setShowSender((previous) => !previous)}
        >
          {showSender ? "Hide" : "Edit"} sender identity
        </button>

        {showSender && (
          <div className="space-y-3 rounded-xl border border-white/10 bg-black/20 p-3">
            <Field label="Your name">
              <input
                className="input"
                value={sender.name}
                onChange={(e) =>
                  setSender({ ...sender, name: e.target.value })
                }
              />
            </Field>

            <Field label="Your company">
              <input
                className="input"
                value={sender.company}
                onChange={(e) =>
                  setSender({ ...sender, company: e.target.value })
                }
              />
            </Field>

            <Field label="Your email">
              <input
                className="input"
                type="email"
                value={sender.email ?? ""}
                onChange={(e) =>
                  setSender({ ...sender, email: e.target.value })
                }
                placeholder="your@email.com"
              />
            </Field>

            <Field label="Value proposition">
              <textarea
                className="input min-h-[60px]"
                value={sender.value_proposition}
                onChange={(e) =>
                  setSender({
                    ...sender,
                    value_proposition: e.target.value,
                  })
                }
              />
            </Field>

            <Field label="Offer (optional)">
              <input
                className="input"
                value={sender.offer ?? ""}
                onChange={(e) =>
                  setSender({
                    ...sender,
                    offer: e.target.value,
                  })
                }
                placeholder="Free initial consultation"
              />
            </Field>

            <p className="text-xs text-zinc-500">
              Sender details are saved in this browser. This email
              address will be included in the sender profile sent
              with research requests.
            </p>

            <button
              type="button"
              className="btn-primary w-full"
              onClick={saveSender}
            >
              Save sender identity
            </button>
          </div>
        )}
      </div>

      {error && (
        <p className="mt-3 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
          {error}
        </p>
      )}

      {savedMsg && (
        <p className="mt-3 text-sm text-emerald-300">
          {savedMsg}
        </p>
      )}

      <button
        className="btn-primary mt-4 w-full"
        disabled={busy}
        onClick={() => void submit()}
      >
        {busy ? <Spinner /> : "▶"}{" "}
        {mode === "single"
          ? "Run research agent"
          : `Run batch (${batch.length || 0})`}
      </button>
    </div>
  );
}
