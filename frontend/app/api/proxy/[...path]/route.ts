import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

const BACKEND = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

async function handler(req: NextRequest, { params }: { params: { path: string[] } }) {
  const path = params.path.join("/");
  // Only forward the API surface this app uses (not an open proxy).
  if (!(path === "health" || path.startsWith("api/v1/"))) {
    return NextResponse.json({ detail: "Not found" }, { status: 404 });
  }
  const headers: Record<string, string> = {};
  const contentType = req.headers.get("content-type");
  if (contentType) headers["content-type"] = contentType;
  if (process.env.BACKEND_API_KEY) headers["x-api-key"] = process.env.BACKEND_API_KEY;

  const hasBody = req.method !== "GET" && req.method !== "HEAD";
  try {
    const upstream = await fetch(`${BACKEND}/${path}${req.nextUrl.search}`, {
      method: req.method,
      headers,
      body: hasBody ? await req.text() : undefined,
      cache: "no-store",
    });
    const out = new NextResponse(await upstream.arrayBuffer(), { status: upstream.status });
    for (const h of ["content-type", "content-disposition"]) {
      const v = upstream.headers.get(h);
      if (v) out.headers.set(h, v);
    }
    return out;
  } catch {
    return NextResponse.json({ detail: `Backend unreachable at ${BACKEND}. Is it running?` }, { status: 502 });
  }
}

export { handler as GET, handler as POST, handler as PATCH, handler as DELETE };
