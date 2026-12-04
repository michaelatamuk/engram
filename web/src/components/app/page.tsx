import type { ComponentChild } from "preact";

export function Page({
  title,
  description,
  actions,
  tabs,
  tools,
  class: className,
  children,
}: {
  title: string;
  description?: ComponentChild;
  actions?: ComponentChild;
  tabs?: ComponentChild;
  tools?: ComponentChild;
  class?: string;
  children: ComponentChild;
}) {
  return (
    <div class={className ? `page ${className}` : "page"}>
      <header class="page-head">
        <div class="page-title">
          <h1>{title}</h1>
          {description ? <p class="muted">{description}</p> : null}
        </div>
        {actions ? <div class="page-actions">{actions}</div> : null}
      </header>
      {tabs ? <div class="page-tabs">{tabs}</div> : null}
      {tools ? <div class="page-tools">{tools}</div> : null}
      {children}
    </div>
  );
}
