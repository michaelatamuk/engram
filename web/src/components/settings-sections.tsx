import type { SettingItem, SettingsResponse } from "../api/types";
import type { SettingsController } from "../hooks/use-settings";
import { SettingControl } from "./setting-control";
import { SIMPLE } from "./settings-helpers";
import { SettingsGroup } from "./settings-section";

export function SettingsSections({
  controller,
  data,
}: {
  controller: SettingsController;
  data: SettingsResponse;
}) {
  const { mode, query, open, pending, reveal, tested, setValue, resetControl, showReveal } =
    controller;
  const items = data.settings;
  const byKey = new Map(items.map((item) => [item.key, item]));
  const needle = query.value.trim().toLowerCase();

  const matches = (item: SettingItem) =>
    !needle ||
    `${item.label} ${item.help} ${item.key} ${item.group}`
      .toLowerCase()
      .includes(needle);

  const simpleItems = SIMPLE.map((key) => byKey.get(key)).filter(
    (item): item is SettingItem => Boolean(item),
  );

  const groups = data.groups.map((group) => ({
    group,
    entries: items.filter((item) => item.group === group && matches(item)),
  }));

  const currentValue = (item: SettingItem): unknown =>
    item.key in pending.value ? pending.value[item.key] : item.value;

  const changed = (item: SettingItem): boolean => item.key in pending.value;

  const renderControl = (item: SettingItem) => {
    const value = currentValue(item);
    return (
      <SettingControl
        key={item.key}
        item={item}
        value={value}
        changed={changed(item)}
        secretValue={item.key in pending.value ? String(value ?? "") : ""}
        reveal={reveal.value === item.key}
        onValue={(next) => setValue(item.key, next)}
        onReset={() => resetControl(item.key, item.default)}
        onReveal={() => showReveal(item.key)}
      />
    );
  };

  return (
    <>
      {mode.value === "advanced" ? (
        <div class="toolbar">
          <input
            value={query.value}
            placeholder="Search settings…"
            aria-label="Search settings"
            onInput={(event) => {
              query.value = (event.currentTarget as HTMLInputElement).value;
            }}
          />
        </div>
      ) : null}

      {mode.value === "simple" ? (
        <section class="section">
          <h2>The everyday choices</h2>
          {simpleItems.filter(matches).map(renderControl)}
        </section>
      ) : (
        groups.map(({ group, entries }) =>
          entries.length === 0 ? null : (
            <SettingsGroup
              key={group}
              group={group}
              entries={entries}
              open={open.value.includes(group)}
              searching={Boolean(needle)}
              testState={
                tested.value[group === "Answers" ? "answers" : "meaning"] ?? ""
              }
              onToggle={() => {
                open.value = open.value.includes(group)
                  ? open.value.filter((item) => item !== group)
                  : [...open.value, group];
              }}
              onTest={() => controller.test(group === "Answers" ? "answers" : "meaning")}
              renderControl={renderControl}
            />
          ),
        )
      )}
    </>
  );
}
