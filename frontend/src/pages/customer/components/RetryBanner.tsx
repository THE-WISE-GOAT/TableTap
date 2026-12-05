import { useOutboxStore } from "../../../store/outbox";
import { translate, type Lang } from "../../../lib/i18n";
import { useOnlineStatus } from "../useOnlineStatus";

export function RetryBanner({ lang }: { lang: Lang }) {
  const online = useOnlineStatus();
  const items = useOutboxStore((state) => state.items);
  const sending = useOutboxStore((state) => state.sending);
  const error = useOutboxStore((state) => state.error);
  const flush = useOutboxStore((state) => state.flush);
  const discard = useOutboxStore((state) => state.discard);
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);

  if (items.length === 0 && !error) return null;

  const canRetry = online && !sending;

  return (
    <div
      role="status"
      aria-live="polite"
      className="mx-4 mt-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-amber-950 shadow-sm"
    >
      <div className="flex items-start gap-2">
        <svg
          viewBox="0 0 20 20"
          className="mt-0.5 h-4 w-4 shrink-0 text-amber-600"
          fill="currentColor"
          aria-hidden="true"
        >
          <path d="M10 2a8 8 0 1 0 0 16 8 8 0 0 0 0-16Zm.9 11.2a.9.9 0 1 1-1.8 0V9.4a.9.9 0 0 1 1.8 0v3.8Zm0-5.6a.9.9 0 1 1-1.8 0 .9.9 0 0 1 1.8 0Z" />
        </svg>

        <div className="min-w-0 flex-1">
          {sending ? (
            <p className="text-xs font-medium">{t("sendingQueued")}</p>
          ) : !online ? (
            <p className="text-xs">
              <span className="font-semibold">{t("offlineQueued")}. </span>
              {t("queuedNotice")}
            </p>
          ) : (
            <p className="text-xs">
              <span className="font-semibold">{items.length}</span> {t("queuedCount")}
            </p>
          )}

          {error ? <p className="mt-1 text-[11px] text-red-700">{error}</p> : null}

          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!canRetry}
              onClick={() => void flush()}
              className="rounded-lg bg-amber-600 px-2.5 py-1 text-[11px] font-semibold text-white disabled:opacity-50"
            >
              {t("retry")}
            </button>
            {error && items[0] ? (
              <button
                type="button"
                onClick={() => void discard(items[0].id)}
                className="rounded-lg border border-amber-400 px-2.5 py-1 text-[11px] font-semibold text-amber-900"
              >
                {t("discard")}
              </button>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
