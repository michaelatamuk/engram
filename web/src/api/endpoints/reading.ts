import type {
  Highlight,
  PdfResponse,
  ReadingItem,
  ReviewCard,
} from "../types";
import { getJson, postJson } from "./http";

export const readingApi = {
  noteHighlights: (path: string) =>
    getJson<{ items: Highlight[] }>(
      `/api/highlights?path=${encodeURIComponent(path)}`,
    ),
  addHighlight: (path: string, quote: string, comment: string) =>
    postJson<{ id: number; path: string }>("/api/highlights", {
      path,
      quote,
      comment,
    }),
  addHighlightWithMeta: (
    path: string,
    quote: string,
    comment: string,
    start: number | null,
    end: number | null,
    page: number | null,
    rects?: { x: number; y: number; width: number; height: number }[],
  ) =>
    postJson<{ id: number; path: string }>("/api/highlights", {
      path,
      quote,
      comment,
      start,
      end,
      page,
      rects,
    }),
  deleteHighlight: (id: number) =>
    postJson<{ deleted: number }>("/api/highlights/delete", { id }),
  reading: () => getJson<{ items: ReadingItem[] }>("/api/reading"),
  refreshFeed: (url: string, limit = 10) =>
    postJson<{
      feed: string;
      imported: number;
      skipped: number;
      error?: string;
    }>("/api/feeds/refresh", { url, limit }),
  saveReading: (url: string, author = "") =>
    postJson<{ path: string; duplicate?: boolean; error?: string }>(
      "/api/reading",
      { url, author },
    ),
  setReadingStatus: (path: string, status: string) =>
    postJson<{ path: string; value: unknown }>("/api/reading/status", {
      path,
      status,
    }),
  highlights: (q = "") =>
    getJson<{ items: Highlight[] }>(
      `/api/highlights?q=${encodeURIComponent(q)}`,
    ),
  highlightToNote: (id: number) =>
    postJson<{ path: string; duplicate: boolean }>("/api/highlights/note", {
      id,
    }),
  exportHighlight: (id: number) =>
    getJson<{ text: string; filename: string }>(
      `/api/highlights/export?id=${id}`,
    ),
  pdf: (path: string) =>
    getJson<PdfResponse>(`/api/pdf?path=${encodeURIComponent(path)}`),
  reviewsDue: (limit = 20) =>
    getJson<{ items: ReviewCard[] }>(`/api/reviews/due?limit=${limit}`),
  addReview: (highlightId: number) =>
    postJson<{ highlight_id: number; due: string }>("/api/reviews", {
      highlight_id: highlightId,
    }),
  answerReview: (id: number, result: "remembered" | "forgot" | "later") =>
    postJson<{ id: number; due: string; interval: number }>(
      "/api/reviews/answer",
      { id, result },
    ),
};
