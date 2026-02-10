const API = "/api"

function formatErrorDetail(detail: unknown): string {
  if (typeof detail === "string") return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const parts = (detail as { loc?: unknown[]; msg?: string }[]).map((e) => e.msg ?? JSON.stringify(e))
    return parts.join(". ")
  }
  return typeof detail === "object" && detail !== null ? JSON.stringify(detail) : "Request failed"
}

async function checkOk(res: Response) {
  if (!res.ok) {
    const text = await res.text()
    let message = text
    try {
      const j = JSON.parse(text)
      const detail = j.detail ?? j.message ?? text
      message = formatErrorDetail(detail)
    } catch {
      // use text as-is
    }
    throw new Error(message)
  }
  return res
}

export async function getHorizons(): Promise<{ label: string; value: string }[]> {
  const res = await fetch(`${API}/horizons`)
  await checkOk(res)
  return res.json()
}

export async function getPredictions(): Promise<import("./types").PredictionsResponse> {
  const res = await fetch(`${API}/predictions`)
  await checkOk(res)
  return res.json()
}

export async function createPrediction(symbol: string, horizon: string): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API}/predictions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol: symbol.trim().toUpperCase(), horizon }),
  })
  await checkOk(res)
  return res.json()
}

export async function getPrediction(id: number): Promise<import("./types").Prediction> {
  const res = await fetch(`${API}/predictions/${id}`)
  await checkOk(res)
  return res.json()
}

export async function getPredictionSnapshots(id: number): Promise<import("./types").SnapshotDay[]> {
  const res = await fetch(`${API}/predictions/${id}/snapshots`)
  await checkOk(res)
  return res.json()
}

export async function getPrices(symbol: string): Promise<import("./types").PriceRow[]> {
  const res = await fetch(`${API}/prices/${encodeURIComponent(symbol)}`)
  await checkOk(res)
  return res.json()
}

export async function archivePrediction(id: number): Promise<void> {
  const res = await fetch(`${API}/predictions/${id}/archive`, { method: "POST" })
  await checkOk(res)
}

export async function deletePrediction(id: number): Promise<void> {
  const res = await fetch(`${API}/predictions/${id}`, { method: "DELETE" })
  await checkOk(res)
}

export async function getArchived(page = 0, pageSize = 20): Promise<import("./types").ArchivedPage> {
  const res = await fetch(`${API}/archived?page=${page}&page_size=${pageSize}`)
  await checkOk(res)
  return res.json()
}

export async function restoreArchived(id: number): Promise<void> {
  const res = await fetch(`${API}/archived/${id}/restore`, { method: "POST" })
  await checkOk(res)
}

export async function getAnalytics(): Promise<import("./types").Analytics> {
  const res = await fetch(`${API}/analytics`)
  await checkOk(res)
  return res.json()
}

export async function refresh(): Promise<{ ok: boolean; resolved: number; unresolvable: number }> {
  const res = await fetch(`${API}/refresh`, { method: "POST" })
  await checkOk(res)
  return res.json()
}

export async function backfill(): Promise<{ ok: boolean; backfilled: number; errors: [number, string, string][] }> {
  const res = await fetch(`${API}/backfill`, { method: "POST" })
  await checkOk(res)
  return res.json()
}
