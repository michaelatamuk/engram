import {
  HealthSection,
  UsageSection,
} from "../components/settings/section-parts";
import { SettingsHeader } from "../components/settings/header";
import { SettingsMaintenance } from "../components/settings/maintenance";
import { SettingsSaveBar } from "../components/settings/save-bar";
import { SettingsSections } from "../components/settings/sections";
import { AgentActivityPanel } from "../components/settings/agents";
import { AgentTokensPanel } from "../components/settings/agent-tokens";
import { BookmarkletPanel } from "../components/settings/bookmarklet";
import { CalendarPanel } from "../components/settings/calendar";
import { DailyPanel } from "../components/settings/daily";
import { EmailPanel } from "../components/settings/email";
import { GitPanel } from "../components/settings/git-sync";
import { HygienePanel } from "../components/settings/hygiene";
import { ImportPanel } from "../components/settings/imports";
import { MemoryPanel } from "../components/settings/memory";
import { PropertySchemaPanel } from "../components/settings/property-schema";
import { ProposalsPanel } from "../components/settings/proposals";
import { SavedSearchesPanel } from "../components/settings/saved-searches";
import { SharedLinksPanel } from "../components/settings/shared-links";
import { TrashPanel } from "../components/settings/trash";
import { useSettings } from "../hooks/settings/use-settings";

export function SettingsView() {
  const controller = useSettings();

  if (!controller.data.value) {
    return controller.error.value ? (
      <div class="panel">
        <h2>Could not load settings</h2>
        <p class="muted">{controller.error.value}</p>
      </div>
    ) : (
      <>
        <div class="skeleton" />
        <div class="skeleton" />
      </>
    );
  }

  const data = controller.data.value;

  return (
    <div class="settings-page">
      <SettingsHeader controller={controller} />
      {controller.health.value ? (
        <HealthSection health={controller.health.value} />
      ) : null}
      <SettingsSections controller={controller} data={data} />
      <UsageSection usage={controller.usage.value} />
      <SettingsMaintenance controller={controller} />
      <PropertySchemaPanel />
      <ProposalsPanel />
      <AgentActivityPanel />
      <AgentTokensPanel />
      <HygienePanel />
      <MemoryPanel />
      <DailyPanel />
      <CalendarPanel />
      <ImportPanel />
      <EmailPanel />
      <GitPanel />
      <BookmarkletPanel />
      <SavedSearchesPanel />
      <SharedLinksPanel />
      <TrashPanel />
      <SettingsSaveBar controller={controller} />
    </div>
  );
}
