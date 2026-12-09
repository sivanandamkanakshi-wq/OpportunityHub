export async function apiRequest(path, options = {}) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      credentials: "include",
      ...options
    });
  } catch {
    throw new Error("Could not reach the OpportunityHub API. Start the Flask backend on port 5000.");
  }

  let result = {};
  try {
    result = await response.json();
  } catch {
    throw new Error(`The API returned an invalid response (HTTP ${response.status}).`);
  }

  if (!response.ok) {
    const fields = result.fields ? Object.values(result.fields).join(" ") : "";
    const error = new Error(fields || result.error || `Request failed (HTTP ${response.status}).`);
    error.status = response.status;
    throw error;
  }

  return result;
}

export function jsonOptions(body, method = "POST") {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  };
}

export function initialsFor(name, fallback = "U") {
  return String(name || "").trim().split(/\s+/).slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase()).join("") || fallback;
}

export function formatDate(value, fallback = "Date not provided") {
  if (!value) return fallback;
  const iso = value.includes("T")
    ? value
    : value.length === 10
      ? `${value}T00:00:00`
      : `${value.replace(" ", "T")}Z`;
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime())
    ? "Date unavailable"
    : new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(parsed);
}
