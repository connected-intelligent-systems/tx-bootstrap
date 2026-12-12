import { timingSafeEqual } from "node:crypto";
import {
  headerValue,
  requireParticipant,
} from "@tx-bootstrap/core/server/http/auth.js";
import {
  configurationError,
  unauthorized,
} from "@tx-bootstrap/core/server/http/errors.js";

export function createAuth(config) {
  const { mode, apiKey, header, allowedUsers } = config.adminAuth;
  const forwarded = mode === "forwarded-header" || mode === "forwarded";

  function requireAdmin(request) {
    if (mode === "network" || mode === "none") return;

    if (mode === "api-key") {
      if (!apiKey?.trim())
        throw configurationError(
          "OPERATOR_CONSOLE_API_KEY is required when OPERATOR_CONSOLE_AUTH_MODE=api-key",
        );
      const value = request.headers["x-api-key"];
      if (typeof value !== "string") throw unauthorized();
      const supplied = Buffer.from(value);
      const expected = Buffer.from(apiKey);
      if (
        supplied.length === expected.length &&
        timingSafeEqual(supplied, expected)
      )
        return;
      throw unauthorized();
    }

    if (forwarded) {
      const user = headerValue(request.headers[header]);
      if (user && (!allowedUsers.size || allowedUsers.has(user))) return;
      throw unauthorized();
    }

    throw configurationError(`Unsupported OPERATOR_CONSOLE_AUTH_MODE: ${mode}`);
  }

  function eventActor(request) {
    // Attribute events only to the identity source checked by requireAdmin.
    if (forwarded) return headerValue(request.headers[header]) || "operator";
    if (mode === "api-key") return "api-key";
    return "operator";
  }

  return { requireAdmin, eventActor };
}

export type Auth = ReturnType<typeof createAuth>;

export { headerValue, requireParticipant };
