import type { JSX } from "preact";

import type { SettingItem } from "../api/types";
import { controlId, display } from "./settings-helpers";

export function SettingControl({
  item,
  value,
  changed,
  secretValue,
  reveal,
  onValue,
  onReset,
  onReveal,
}: {
  item: SettingItem;
  value: unknown;
  changed: boolean;
  secretValue: string;
  reveal: boolean;
  onValue: (value: unknown) => void;
  onReset: () => void;
  onReveal: () => void;
}) {
  const id = controlId(item.key);
  const locked = item.locked;

  let input: JSX.Element;
  if (item.kind === "bool") {
    input = (
      <label class="switch">
        <input
          id={id}
          type="checkbox"
          checked={Boolean(value)}
          disabled={locked}
          onChange={(event) => {
            onValue((event.currentTarget as HTMLInputElement).checked);
          }}
        />
        <span>{value ? "On" : "Off"}</span>
      </label>
    );
  } else if (item.kind === "choice") {
    input = (
      <select
        id={id}
        value={String(value ?? "")}
        disabled={locked}
        onChange={(event) => {
          onValue((event.currentTarget as HTMLSelectElement).value);
        }}
      >
        {item.choices.map((choice) => (
          <option value={choice} key={choice}>
            {choice}
          </option>
        ))}
      </select>
    );
  } else if (item.secret) {
    input = (
      <div class="toolbar">
        <input
          id={id}
          type={reveal ? "text" : "password"}
          value={secretValue}
          disabled={locked}
          placeholder={item.is_set ? "•••••••• (saved)" : "not set"}
          autocomplete="new-password"
          onInput={(event) => {
            onValue((event.currentTarget as HTMLInputElement).value);
          }}
        />
        <button
          class="button ghost"
          type="button"
          onClick={onReveal}
          disabled={!secretValue}
        >
          Reveal 10s
        </button>
        <button
          class="button ghost"
          type="button"
          onClick={() => onValue("")}
          disabled={locked || !item.is_set}
        >
          Clear
        </button>
      </div>
    );
  } else {
    const kind =
      item.kind === "int"
        ? "number"
        : item.kind === "float" || item.kind === "nullable_float"
          ? "number"
          : "text";
    input = (
      <div class="toolbar">
        <input
          id={id}
          type={kind}
          value={value === null || value === undefined ? "" : String(value)}
          min={item.minimum ?? undefined}
          max={item.maximum ?? undefined}
          step={item.kind === "int" ? 1 : "any"}
          disabled={locked}
          onInput={(event) => {
            const raw = (event.currentTarget as HTMLInputElement).value;
            if (item.kind === "int" || item.kind === "float") {
              onValue(raw === "" ? null : Number(raw));
            } else if (item.kind === "nullable_float") {
              onValue(raw === "" ? null : Number(raw));
            } else {
              onValue(raw);
            }
          }}
        />
        {item.unit ? <span class="muted">{item.unit}</span> : null}
      </div>
    );
  }

  return (
    <div class="setting">
      <div class="setting-head">
        <label for={id}>{item.label}</label>
        <span class="muted">
          Default: {display(item.default)}
          {item.restart ? " · restart" : ""}
          {locked ? " · fixed" : ""}
        </span>
      </div>
      <p class="muted">{item.help}</p>
      <div class="setting-control">
        {input}
        {changed ? (
          <button class="chip" type="button" onClick={onReset}>
            Reset to default
          </button>
        ) : null}
        <details class="technical">
          <summary>What does this mean?</summary>
          <p class="muted">
            Technical name: <code>{item.key}</code>. Current value comes from the{" "}
            {item.source}.
            {item.impact ? ` ${item.impact}` : ""}
          </p>
        </details>
      </div>
    </div>
  );
}
