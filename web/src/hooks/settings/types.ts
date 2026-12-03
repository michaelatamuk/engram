import type { Signal } from "@preact/signals";

import type { Health, Job, SettingsResponse } from "../../api/types";
import type { UsageSummary } from "../../components/settings/section-parts";

export type SettingsMode = "simple" | "advanced";

export type SettingsImpactItem = {
  key: string;
  label: string;
  message: string;
};

export type SettingsTestResults = Record<string, string>;

export type SettingsData = {
  data: Signal<SettingsResponse | null>;
  health: Signal<Health | null>;
  pending: Signal<Record<string, unknown>>;
  mode: Signal<SettingsMode>;
  query: Signal<string>;
  open: Signal<string[]>;
  error: Signal<string>;
  notice: Signal<string>;
  saving: Signal<boolean>;
  impact: Signal<SettingsImpactItem[]>;
  reveal: Signal<string>;
  tested: Signal<SettingsTestResults>;
  confirmingReset: Signal<boolean>;
  restartPending: Signal<string[]>;
  job: Signal<Job | null>;
  fileInput: { current: HTMLInputElement | null };
  usage: Signal<UsageSummary | null>;
  dirtyKeys: string[];
  load: () => Promise<void>;
};

export type SettingsActions = {
  save: () => Promise<void>;
  discard: () => void;
  resetEverything: () => Promise<void>;
  exportFile: () => Promise<void>;
  importFile: (file: File) => Promise<void>;
  test: (service: "answers" | "meaning") => Promise<void>;
  reindex: () => Promise<void>;
  showReveal: (key: string) => void;
  setValue: (key: string, value: unknown) => void;
  resetControl: (key: string, value: unknown) => void;
};

export type SettingsController = {
  data: Signal<SettingsResponse | null>;
  health: Signal<Health | null>;
  pending: Signal<Record<string, unknown>>;
  mode: Signal<SettingsMode>;
  query: Signal<string>;
  open: Signal<string[]>;
  error: Signal<string>;
  notice: Signal<string>;
  saving: Signal<boolean>;
  impact: Signal<SettingsImpactItem[]>;
  reveal: Signal<string>;
  tested: Signal<SettingsTestResults>;
  confirmingReset: Signal<boolean>;
  restartPending: Signal<string[]>;
  job: Signal<Job | null>;
  fileInput: { current: HTMLInputElement | null };
  usage: Signal<UsageSummary | null>;
  dirtyKeys: string[];
  save: () => Promise<void>;
  discard: () => void;
  resetEverything: () => Promise<void>;
  exportFile: () => Promise<void>;
  importFile: (file: File) => Promise<void>;
  test: (service: "answers" | "meaning") => Promise<void>;
  reindex: () => Promise<void>;
  showReveal: (key: string) => void;
  setValue: (key: string, value: unknown) => void;
  resetControl: (key: string, value: unknown) => void;
};
