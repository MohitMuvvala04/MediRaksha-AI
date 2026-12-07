const EMAIL_REGEX = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

export function isValidEmail(value) {
  return EMAIL_REGEX.test(String(value || "").trim().toLowerCase());
}

export const PASSWORD_RULES = [
  {
    id: "length",
    label: "12 to 128 characters",
    test: (pw) => pw.length >= 12 && pw.length <= 128,
  },
  {
    id: "upper",
    label: "At least one uppercase letter (A-Z)",
    test: (pw) => /[A-Z]/.test(pw),
  },
  {
    id: "lower",
    label: "At least one lowercase letter (a-z)",
    test: (pw) => /[a-z]/.test(pw),
  },
  {
    id: "digit",
    label: "At least one number (0-9)",
    test: (pw) => /\d/.test(pw),
  },
  {
    id: "special",
    label: "At least one special character",
    test: (pw) => /[^A-Za-z0-9]/.test(pw),
  },
];

export function validatePasswordStrength(password) {
  const pw = String(password || "");
  for (const rule of PASSWORD_RULES) {
    if (!rule.test(pw)) {
      return `Password requirement not met: ${rule.label}.`;
    }
  }
  return "";
}

export function extractAuthError(err, fallbackMessage) {
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const firstMsg = detail[0]?.msg || "";
    return firstMsg.replace(/^Value error,\s*/i, "") || fallbackMessage;
  }
  return err?.message || fallbackMessage;
}
