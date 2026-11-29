import request from "supertest";
import { describe, expect, it } from "vitest";
import { createApp, rankTerminologyRecords } from "./app.js";

const app = createApp();

describe("API boundary", () => {
  it("reports service health with a correlation ID", async () => {
    const response = await request(app).get("/api/v1/health");
    expect(response.status).toBe(200);
    expect(response.body.data.status).toBe("ok");
    expect(response.headers["x-request-id"]).toBeTruthy();
  });

  it("allows a development frontend when Vite selects another loopback port", async () => {
    const origin = "http://localhost:5174";
    const response = await request(app).get("/api/v1/health").set("Origin", origin);
    expect(response.status).toBe(200);
    expect(response.headers["access-control-allow-origin"]).toBe(origin);
  });

  it("does not grant cross-origin access to an unconfigured remote origin", async () => {
    const response = await request(app).get("/api/v1/health").set("Origin", "https://untrusted.example");
    expect(response.status).toBe(200);
    expect(response.headers["access-control-allow-origin"]).toBeUndefined();
  });

  it("returns a structured error for protected endpoints", async () => {
    const response = await request(app).get("/api/v1/patients");
    expect(response.status).toBe(401);
    expect(response.body.error.code).toBe("UNAUTHENTICATED");
  });

  it("returns a structured 404 for unknown routes", async () => {
    const response = await request(app).get("/api/v1/no-such-resource");
    expect(response.status).toBe(404);
    expect(response.body.error.code).toBe("NOT_FOUND");
  });

  it("ranks exact and primary-field prefix terminology matches before generic substrings", () => {
    const sample = [
      { normalizedBrand: "acuvin tablet", normalizedGeneric: "paracetamol acetaminophen tramadol" },
      { normalizedBrand: "calpol 120mg", normalizedGeneric: "paracetamol" },
      { normalizedBrand: "paracetamol 500mg", normalizedGeneric: "paracetamol" },
      { normalizedBrand: "paracet", normalizedGeneric: "paracetamol" },
    ];
    const ranked = rankTerminologyRecords(sample, "paracet", ["normalizedBrand", "normalizedGeneric"], 10);
    expect(ranked.map((item) => item.normalizedBrand)).toEqual([
      "paracet",
      "paracetamol 500mg",
      "acuvin tablet",
      "calpol 120mg",
    ]);
  });
});
