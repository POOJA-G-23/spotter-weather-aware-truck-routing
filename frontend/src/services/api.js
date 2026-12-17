const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

async function requestJson(path, options = {}) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), options.timeoutMs || 45000);

  try {
    const resp = await fetch(`${API_BASE}${path}`, {
      ...options,
      signal: options.signal || controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });

    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const detail =
        data.error ||
        (data.details ? JSON.stringify(data.details) : null) ||
        `Request failed with status ${resp.status}`;
      throw new Error(detail);
    }
    return data;
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error("Request timed out while contacting routing/weather services.");
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function searchLocations(query, signal) {
  if (!query || query.trim().length < 2) return [];
  const data = await requestJson(
    `/routing/geocode/?q=${encodeURIComponent(query.trim())}&limit=5`,
    { method: "GET", signal, timeoutMs: 12000 }
  );
  return data.results || [];
}

export async function analyzeRoutes(payload) {
  return requestJson("/recommendations/analyze/", {
    method: "POST",
    body: JSON.stringify(payload),
    timeoutMs: 60000,
  });
}

export async function fetchRiskRules() {
  return requestJson("/risk/rules/", { method: "GET", timeoutMs: 10000 });
}
