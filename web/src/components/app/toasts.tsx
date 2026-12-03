import { toasts } from "../../store";

export function Toasts() {
  if (toasts.value.length === 0) {
    return null;
  }

  return (
    <div class="toasts" role="status" aria-live="polite">
      {toasts.value.map((toast) => (
        <div class="toast" key={toast.id}>
          {toast.text}
        </div>
      ))}
    </div>
  );
}
