import type { NoteController } from "../../../hooks/use-note";

export function NoteProperties({
  controller,
}: {
  controller: Pick<
    NoteController,
    "props" | "propDrafts" | "propChecked" | "saveProperty"
  >;
}) {
  const { props, propDrafts, propChecked, saveProperty } = controller;

  return (
    <>
      {props.value.schema.length > 0 ? (
        <div class="panel" style="margin-top:16px">
          <h2>Properties</h2>
          {props.value.schema.map((def) => {
            const value = props.value.values[def.name];
            const text =
              propDrafts.value[def.name] ??
              (Array.isArray(value) ? value.join(", ") : String(value ?? ""));
            const id = `prop-${def.name.replace(/[^a-z0-9]+/gi, "-")}`;
            return (
              <label class="property" key={def.name} for={id}>
                <span>{def.name}</span>
                {def.type === "checkbox" ? (
                  <input
                    id={id}
                    type="checkbox"
                    checked={propChecked.value[def.name] ?? false}
                    onChange={(event) => {
                      const checked = (
                        event.currentTarget as HTMLInputElement
                      ).checked;
                      propChecked.value = {
                        ...propChecked.value,
                        [def.name]: checked,
                      };
                      void saveProperty(
                        def.name,
                        def.type,
                        checked ? "true" : "false",
                      );
                    }}
                  />
                ) : def.type === "select" ? (
                  <select
                    id={id}
                    value={text}
                    onChange={(event) => {
                      const next = (event.currentTarget as HTMLSelectElement)
                        .value;
                      propDrafts.value = {
                        ...propDrafts.value,
                        [def.name]: next,
                      };
                      void saveProperty(def.name, def.type, next);
                    }}
                  >
                    <option value="">—</option>
                    {def.options.map((option) => (
                      <option value={option} key={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    id={id}
                    type={
                      def.type === "number"
                        ? "number"
                        : def.type === "date"
                          ? "date"
                          : "text"
                    }
                    value={text}
                    placeholder={
                      def.type === "multi-select"
                        ? "comma, separated"
                        : def.type
                    }
                    onInput={(event) => {
                      propDrafts.value = {
                        ...propDrafts.value,
                        [def.name]: (event.currentTarget as HTMLInputElement)
                          .value,
                      };
                    }}
                    onBlur={() =>
                      void saveProperty(
                        def.name,
                        def.type,
                        propDrafts.value[def.name] ?? "",
                      )
                    }
                  />
                )}
              </label>
            );
          })}
        </div>
      ) : null}
    </>
  );
}
