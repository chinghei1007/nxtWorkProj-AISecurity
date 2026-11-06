import { describe, expect, it } from "vitest";
import { parseProfiles } from "./config.js";

describe("shared model configuration", () => {
  it("retains the legacy Groq default", () => {
    expect(parseProfiles(undefined, {})[0]).toMatchObject({ model: "openai/gpt-oss-120b", apiKeyEnv: "GROQ_API_KEY" });
  });
  it("uses the configured model and secret", () => {
    expect(parseProfiles(undefined, { SHARED_MODEL_NAME: "Example", SHARED_MODEL_ID: "model-id", SHARED_MODEL_BASE_URL: "https://example.com/v1", SHARED_MODEL_API_KEY: "secret" })[0]).toMatchObject({ label: "Example", model: "model-id", baseUrl: "https://example.com/v1", apiKeyEnv: "SHARED_MODEL_API_KEY" });
  });
  it("never falls back to the old key for a new endpoint", () => {
    expect(parseProfiles(undefined, { SHARED_MODEL_BASE_URL: "https://example.com/v1", GROQ_API_KEY: "old" })[0]?.apiKeyEnv).toBe("SHARED_MODEL_API_KEY");
  });
  it("honors explicit profiles over individual settings", () => {
    expect(parseProfiles(JSON.stringify([{ id: "custom", label: "Custom", provider: "openai-compatible", model: "custom-model", baseUrl: "https://example.com/v1", apiKeyEnv: "CUSTOM_KEY" }]), { SHARED_MODEL_ID: "ignored" })[0]?.model).toBe("custom-model");
  });
});
