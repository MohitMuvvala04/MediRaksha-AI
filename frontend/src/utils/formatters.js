/**
 * Shared formatting and data-extraction helpers for MediRaksha AI.
 */

export function formatNumber(value, maximumFractionDigits = 2) {
  if (value === null || value === undefined || value === "") return "0";
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return "0";

  return numeric.toLocaleString("en-IN", {
    maximumFractionDigits,
  });
}

export function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return String(value).slice(0, 10) || "—";
  }

  return date.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";

  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatRoleLabel(role) {
  if (!role) return "Healthcare Staff";
  return String(role)
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function getField(item, keys, fallback = "—") {
  if (!item || typeof item !== "object") return fallback;
  for (const key of keys) {
    const val = item[key];
    if (val !== undefined && val !== null && val !== "") {
      return val;
    }
  }
  return fallback;
}

export function extractRecords(response, extraKeys = []) {
  if (Array.isArray(response)) return response;
  if (!response || typeof response !== "object") return [];

  const candidateKeys = [
    "data",
    "items",
    ...extraKeys,
    "results",
    "records",
  ];

  for (const key of candidateKeys) {
    if (Array.isArray(response[key])) {
      return response[key];
    }
  }

  return [];
}

export function exportToCsv(filename, columns, rows) {
  if (!Array.isArray(rows) || rows.length === 0) return;

  const escapeCell = (val) => {
    let str = val === null || val === undefined ? "" : String(val);
    // Guard against spreadsheet formula injection while preserving plain negative numbers
    if (/^[=+@\t\r]/.test(str) || (/^-/.test(str) && !/^-\d+(\.\d+)?$/.test(str))) {
      str = `'${str}`;
    }
    const escaped = str.replace(/"/g, '""');
    return /[",\n]/.test(escaped) ? `"${escaped}"` : escaped;
  };

  const header = columns.map((col) => escapeCell(col.label)).join(",");
  const body = rows.map((row) =>
    columns
      .map((col) => {
        const raw =
          typeof col.exportValue === "function"
            ? col.exportValue(row)
            : row[col.key];
        return escapeCell(raw);
      })
      .join(",")
  );

  const csvContent = [header, ...body].join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.setAttribute("download", filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
