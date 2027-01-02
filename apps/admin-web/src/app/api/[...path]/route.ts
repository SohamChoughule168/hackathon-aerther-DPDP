import { NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
  "accept-encoding",
]);

const RES_STRIP = new Set([
  "connection",
  "keep-alive",
  "transfer-encoding",
  "content-encoding",
  "content-length",
]);

async function proxy(request: NextRequest): Promise<Response> {
  const targetBase = (
    process.env.INTERNAL_API_BASE_URL ||
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    "http://127.0.0.1:8000"
  ).replace(/\/$/, "");
  const targetUrl = `${targetBase}${request.nextUrl.pathname}${request.nextUrl.search}`;

  const fwdHeaders = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP.has(key.toLowerCase())) {
      fwdHeaders.append(key, value);
    }
  });

  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  const rawBody = hasBody ? await request.arrayBuffer() : undefined;

  try {
    const upstream = await fetch(targetUrl, {
      method: request.method,
      headers: fwdHeaders,
      body: rawBody && rawBody.byteLength > 0 ? rawBody : undefined,
      redirect: "manual",
      cache: "no-store",
    });

    const outHeaders = new Headers();
    upstream.headers.forEach((value, key) => {
      const lower = key.toLowerCase();
      if (!RES_STRIP.has(lower) && lower !== "set-cookie") {
        outHeaders.append(key, value);
      }
    });
    const cookies =
      typeof upstream.headers.getSetCookie === "function"
        ? upstream.headers.getSetCookie()
        : [];
    for (const c of cookies) {
      outHeaders.append("set-cookie", c);
    }

    if (upstream.status === 204 || upstream.status === 205 || upstream.status === 304) {
      return new Response(null, { status: upstream.status, headers: outHeaders });
    }
    const buf = await upstream.arrayBuffer();
    return new Response(buf, { status: upstream.status, headers: outHeaders });
  } catch (err) {
    return Response.json(
      {
        error: {
          code: "UPSTREAM_API_UNREACHABLE",
          message: `Admin console proxy failed to reach Consent Manager API (${err instanceof Error ? err.name : "Error"}).`,
        },
      },
      { status: 502 }
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
export const HEAD = proxy;
export const OPTIONS = proxy;
