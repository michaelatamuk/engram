import { useSignal, type Signal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../api/client";
import { enqueueUrl, enqueueCapture, isOfflineError } from "../lib/offline";
import {
  bumpData,
  captureDraft,
  captureOpen,
  navigate,
  pushToast,
} from "../store";

const URL_PATTERN = /^https?:\/\/\S+$/i;

export function asTags(value: string): string[] {
  return value
    .split(",")
    .map((tag) => tag.trim().toLowerCase())
    .filter(Boolean);
}

export type CaptureController = {
  text: Signal<string>;
  tags: Signal<string>;
  url: Signal<string>;
  busy: Signal<string>;
  error: Signal<string>;
  recording: Signal<boolean>;
  textArea: { current: HTMLTextAreaElement | null };
  close: () => void;
  saveUrl: () => Promise<void>;
  saveText: () => Promise<void>;
  toggleRecording: () => Promise<void>;
};

export function useCapture(): CaptureController {
  const initial =
    typeof window !== "undefined" && window.location.pathname === "/capture"
      ? new URLSearchParams(window.location.search)
      : null;
  const text = useSignal(initial?.get("text") ?? "");
  const tags = useSignal("");
  const url = useSignal(initial?.get("url") ?? "");
  const busy = useSignal("");
  const error = useSignal("");
  const recording = useSignal(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const cancelled = useRef(false);
  const appliedDraft = useRef(false);
  const textArea = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    if (!captureOpen.value) {
      appliedDraft.current = false;
      return;
    }
    const draft = captureDraft.value;
    if (draft) {
      text.value = draft.text;
      url.value = draft.url;
      captureDraft.value = null;
      appliedDraft.current = true;
      tags.value = "";
      busy.value = "";
      error.value = "";
      textArea.current?.focus();
      return;
    }
    if (window.location.pathname === "/capture") return;
    if (!appliedDraft.current) {
      text.value = "";
      url.value = "";
      tags.value = "";
      busy.value = "";
      error.value = "";
      textArea.current?.focus();
    }
  }, [captureOpen.value, captureDraft.value]);

  const close = () => {
    if (recording.value) {
      cancelled.current = true;
      recorder.current?.stop();
    }
    captureOpen.value = false;
  };

  const saveUrl = async () => {
    const target = url.value.trim() || text.value.trim();
    if (!target) {
      error.value = "Paste a link first.";
      return;
    }
    busy.value = "Reading the page…";
    error.value = "";
    try {
      const result = await api.captureUrl(target, asTags(tags.value));
      if (result.error) {
        error.value = result.error;
        return;
      }
      bumpData();
      pushToast(result.duplicate ? "Already captured" : "Page captured");
      captureOpen.value = false;
      navigate({ name: "note", path: result.path });
    } catch (cause) {
      if (isOfflineError(cause)) {
        await enqueueUrl(target, asTags(tags.value));
        pushToast("Link saved on this device");
        captureOpen.value = false;
        return;
      }
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const saveText = async () => {
    const body = text.value.trim();
    if (!body) {
      error.value = "Write something first.";
      return;
    }
    if (URL_PATTERN.test(body)) {
      url.value = body;
      return saveUrl();
    }
    busy.value = "Saving…";
    error.value = "";
    try {
      const result = await api.saveCapture(body, asTags(tags.value));
      bumpData();
      pushToast("Captured to the inbox");
      captureOpen.value = false;
      navigate({ name: "note", path: result.path });
    } catch (cause) {
      if (isOfflineError(cause)) {
        await enqueueCapture(body, asTags(tags.value));
        pushToast("Saved on this device; it will sync when online");
        captureOpen.value = false;
        return;
      }
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const toggleRecording = async () => {
    if (recording.value) {
      recorder.current?.stop();
      return;
    }
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined"
    ) {
      error.value = "This browser cannot record audio.";
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const media = new MediaRecorder(stream);
      chunks.current = [];
      media.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.current.push(event.data);
      };
      media.onstop = async () => {
        recording.value = false;
        stream.getTracks().forEach((track) => {
          track.stop();
        });
        if (cancelled.current) {
          cancelled.current = false;
          return;
        }
        const blob = new Blob(chunks.current, {
          type: media.mimeType || "audio/webm",
        });
        if (blob.size === 0) return;

        busy.value = "Transcribing…";
        error.value = "";
        try {
          const result = await api.transcribe(blob);
          if (result.error) {
            error.value = result.error;
            return;
          }
          bumpData();
          pushToast("Voice note captured");
          captureOpen.value = false;
          if (result.path) navigate({ name: "note", path: result.path });
        } catch (cause) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        } finally {
          busy.value = "";
        }
      };
      recorder.current = media;
      media.start();
      recording.value = true;
    } catch (cause) {
      error.value =
        cause instanceof Error
          ? `Microphone unavailable: ${cause.message}`
          : "Microphone unavailable.";
    }
  };

  return {
    text,
    tags,
    url,
    busy,
    error,
    recording,
    textArea,
    close,
    saveUrl,
    saveText,
    toggleRecording,
  };
}
