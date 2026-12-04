// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, download, downloadFile, request, setCsrfToken } from "./client";

function respond(status: number, body: string | null, contentType = "application/json") {
  return new Response(body, { status, headers: body === null ? {} : { "Content-Type": contentType } });
}

function mockFetch(...responses: (Response | Error)[]) {
  const fn = vi.fn();
  for (const r of responses) {
    if (r instanceof Error) fn.mockRejectedValueOnce(r);
    else fn.mockResolvedValueOnce(r);
  }
  vi.stubGlobal("fetch", fn);
  return fn;
}

async function caught(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error("expected a rejection");
}

afterEach(() => {
  vi.unstubAllGlobals();
  setCsrfToken("");
});

describe("request", () => {
  it("returns parsed JSON and sends CSRF and credentials", async () => {
    const fetch = mockFetch(respond(200, JSON.stringify({ id: 1 })));
    setCsrfToken("tok");
    const data = await request<{ id: number }>("/api/manage/events/", {
      method: "POST",
      body: "{}",
    });
    expect(data).toEqual({ id: 1 });
    const [url, init] = fetch.mock.calls[0];
    expect(String(url).endsWith("/api/manage/events/")).toBe(true);
    expect(init.credentials).toBe("include");
    expect(init.headers["X-CSRFToken"]).toBe("tok");
    expect(init.headers["Content-Type"]).toBe("application/json");
  });

  it("returns undefined for 204", async () => {
    mockFetch(respond(204, null));
    await expect(request("/x/", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("reads {code, fields}", async () => {
    mockFetch(
      respond(400, JSON.stringify({ code: "invalid", fields: { title_de: ["required"] } })),
    );
    const err = await caught(request("/x/"));
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toBeInstanceOf(Error);
    expect(err.status).toBe(400);
    expect(err.code).toBe("invalid");
    expect(err.fields).toEqual({ title_de: ["required"] });
  });

  it("reads a list of field names as {field: [code]}", async () => {
    mockFetch(respond(409, JSON.stringify({ code: "page_slug_taken", fields: ["slug"] })));
    const err = await caught(request("/x/"));
    expect(err.code).toBe("page_slug_taken");
    expect(err.fields).toEqual({ slug: ["page_slug_taken"] });
  });

  it("reads {code} without fields", async () => {
    mockFetch(respond(409, JSON.stringify({ code: "venue_in_use" })));
    const err = await caught(request("/x/"));
    expect(err.status).toBe(409);
    expect(err.code).toBe("venue_in_use");
    expect(err.fields).toBeUndefined();
  });

  it("maps DRF {detail} to http_<status>", async () => {
    mockFetch(respond(403, JSON.stringify({ detail: "Authentication credentials were not provided." })));
    const err = await caught(request("/x/"));
    expect(err.status).toBe(403);
    expect(err.code).toBe("http_403");
  });

  it("maps a non-JSON error body to http_<status>", async () => {
    mockFetch(respond(502, "<html>Bad Gateway</html>", "text/html"));
    const err = await caught(request("/x/"));
    expect(err.status).toBe(502);
    expect(err.code).toBe("http_502");
  });

  it("maps a network failure to code network", async () => {
    mockFetch(new TypeError("Failed to fetch"));
    const err = await caught(request("/x/"));
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(0);
    expect(err.code).toBe("network");
  });
});

describe("download", () => {
  it("returns the body as Blob", async () => {
    mockFetch(respond(200, "a;b\n1;2\n", "text/csv"));
    const blob = await download("/api/manage/events/1/export.csv");
    expect(await blob.text()).toBe("a;b\n1;2\n");
  });

  it("reads {code} errors like request", async () => {
    mockFetch(respond(404, JSON.stringify({ code: "not_found" })));
    const err = await caught(download("/x.csv"));
    expect(err.status).toBe(404);
    expect(err.code).toBe("not_found");
  });
});

describe("downloadFile", () => {
  it("returns the Blob and the Content-Disposition header", async () => {
    mockFetch(new Response("x", { status: 200, headers: {
      "Content-Type": "text/csv", "Content-Disposition": 'attachment; filename="s-teilnehmende.csv"',
    } }));
    const { blob, disposition } = await downloadFile("/api/manage/events/1/export.csv");
    expect(await blob.text()).toBe("x");
    expect(disposition).toBe('attachment; filename="s-teilnehmende.csv"');
  });

  it("gives null when the header is missing (or not exposed cross-origin)", async () => {
    mockFetch(respond(200, "x", "text/csv"));
    expect((await downloadFile("/x.csv")).disposition).toBeNull();
  });
});
