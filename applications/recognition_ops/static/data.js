"use strict";

// Shared by the browser and the focused Node regressions. No DOM or credentials.
((root) => {
  class PrecisionError extends Error {
    constructor() {
      super("This browser cannot preserve a large integer in the server response. Use a current browser; no rounded value has been displayed.");
      this.name = "PrecisionError";
    }
  }

  function parseExactJSON(text, parser = JSON.parse) {
    return parser(text, (_key, value, context) => {
      if (typeof value === "number" && !Number.isFinite(value)) {
        throw new Error("The response contains a non-finite numeric value.");
      }
      if (typeof value === "number" && Number.isInteger(value) && !Number.isSafeInteger(value)) {
        // ECMAScript's reviver source retains the numeric token before the
        // Number conversion. Older browsers must fail rather than round it.
        if (!context || typeof context.source !== "string") throw new PrecisionError();
        return context.source;
      }
      return value;
    });
  }

  async function originalJSONBlob(response) {
    const contentType = (response.headers.get("Content-Type") || "").split(";", 1)[0].trim().toLowerCase();
    if (contentType !== "application/json") throw new Error("The server did not return a JSON history export.");
    // Preserve the actual response bytes: parsing and reserializing changes
    // large integer tokens and can invalidate independently retained evidence.
    return response.blob();
  }

  function completionInputs(original, updates, allowedFields) {
    const allowed = new Set(allowedFields);
    if (Object.keys(updates).some((name) => !allowed.has(name))) {
      throw new Error("A completion may update only the declared observation fields.");
    }
    // Do not round-trip frozen timestamps through Date or disabled controls.
    return {...original, ...updates};
  }

  const helpers = Object.freeze({parseExactJSON, originalJSONBlob, completionInputs, PrecisionError});
  if (typeof module === "object" && module.exports) module.exports = helpers;
  else root.RecognitionData = helpers;
})(globalThis);
