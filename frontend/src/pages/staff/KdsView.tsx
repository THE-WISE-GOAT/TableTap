import { useCallback, useEffect, useRef, useState } from "react";
import {
  API_BASE_URL,
  fetchKdsOrders,
  updateOrderStatus,
  type KdsLine,
  type KdsOrder,
} from "./staffApi";
import { formatNpr } from "../../lib/money";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorNote,
  SectionHeader,
  Spinner,
  type Tone,
} from "./ui";

type Filter = "all" | "new" | "cooking" | "ready";

const FILTERS: { id: Filter; label: string }[] = [
  { id: "all", label: "All active" },
  { id: "new", label: "New" },
  { id: "cooking", label: "Cooking" },
  { id: "ready", label: "Ready" },
];

const NEXT_STATUS: Record<string, { status: string; label: string } | undefined> = {
  PENDING: { status: "ACCEPTED", label: "Accept order" },
  ACCEPTED: { status: "PREPARING", label: "Start cooking" },
  PREPARING: { status: "READY", label: "Mark ready" },
  READY: { status: "SERVED", label: "Served — clear" },
};

const STATUS_TONE: Record<string, Tone> = {
  PENDING: "brand",
  ACCEPTED: "info",
  PREPARING: "warn",
  READY: "success",
  SERVED: "neutral",
  CANCELLED: "danger",
};

type Instruction = { label: string; tone: Tone };

function lineInstructions(line: KdsLine): Instruction[] {
  const instructions: Instruction[] = [];
  if (line.allergen_warnings.length > 0) {
    instructions.push({
      label: `Allergy: ${line.allergen_warnings.join(", ")}`,
      tone: "danger",
    });
  }
  if (line.dietary_tags.includes("LACTOSE_FREE")) {
    instructions.push({ label: "Lactose-free", tone: "warn" });
  }
  if (
    line.dietary_tags.some(
      (tag) => tag === "LOW_SUGAR" || tag === "DIABETIC_FRIENDLY",
    )
  ) {
    instructions.push({ label: "Low sugar / diabetic", tone: "warn" });
  }
  if (line.spice) instructions.push({ label: line.spice, tone: "neutral" });
  if (line.notes) instructions.push({ label: `Note: ${line.notes}`, tone: "warn" });
  return instructions;
}

function minutesAgo(iso: string, now: number): string {
  const minutes = Math.max(0, Math.floor((now - new Date(iso).getTime()) / 60000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  return `${hours}h ${minutes % 60}m ago`;
}

type AudioWindow = Window & { webkitAudioContext?: typeof AudioContext };

export function KdsView({ token, slug }: { token: string; slug: string }) {
  const [orders, setOrders] = useState<KdsOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [live, setLive] = useState<"connecting" | "live" | "polling">("connecting");
  const [soundOn, setSoundOn] = useState(true);
  const [filter, setFilter] = useState<Filter>("all");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());

  const audioRef = useRef<AudioContext | null>(null);
  const seenPending = useRef<Set<string> | null>(null);
  const soundRef = useRef(soundOn);
  const refreshTimer = useRef<number | null>(null);

  useEffect(() => {
    soundRef.current = soundOn;
  }, [soundOn]);

  const ensureAudio = useCallback(() => {
    if (!audioRef.current) {
      const Ctor = window.AudioContext ?? (window as AudioWindow).webkitAudioContext;
      if (!Ctor) return null;
      audioRef.current = new Ctor();
    }
    if (audioRef.current.state === "suspended") {
      void audioRef.current.resume();
    }
    return audioRef.current;
  }, []);

  // Browsers only allow audio after a gesture; the first tap anywhere unlocks it.
  useEffect(() => {
    const unlock = () => {
      ensureAudio();
      window.removeEventListener("pointerdown", unlock);
    };
    window.addEventListener("pointerdown", unlock);
    return () => window.removeEventListener("pointerdown", unlock);
  }, [ensureAudio]);

  const playChime = useCallback(() => {
    if (!soundRef.current) return;
    const ctx = audioRef.current;
    if (!ctx || ctx.state !== "running") return;

    // Two rising sine notes: audible across a noisy kitchen, not a fire alarm.
    [880, 1174.66].forEach((frequency, index) => {
      const start = ctx.currentTime + index * 0.18;
      const oscillator = ctx.createOscillator();
      const gain = ctx.createGain();
      oscillator.type = "sine";
      oscillator.frequency.value = frequency;
      gain.gain.setValueAtTime(0.0001, start);
      gain.gain.exponentialRampToValueAtTime(0.22, start + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.17);
      oscillator.connect(gain).connect(ctx.destination);
      oscillator.start(start);
      oscillator.stop(start + 0.2);
    });
  }, []);

  const load = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const feed = await fetchKdsOrders(token, slug);
        setOrders(feed.orders);
        setError(null);

        const pending = new Set(
          feed.orders.filter((order) => order.status === "PENDING").map((order) => order.id),
        );
        const firstLoad = seenPending.current === null;
        const arrived = [...pending].some((id) => !seenPending.current?.has(id));
        seenPending.current = pending;
        if (!firstLoad && arrived) playChime();
      } catch (loadError) {
        setError(
          loadError instanceof Error ? loadError.message : "Could not load orders.",
        );
      } finally {
        setLoading(false);
      }
    },
    [token, slug, playChime],
  );

  // Initial load + the 10-second polling fallback. SSE only makes it faster.
  useEffect(() => {
    void load();
    const poll = window.setInterval(() => void load(true), 10_000);
    const clock = window.setInterval(() => setNow(Date.now()), 20_000);
    const onVisible = () => {
      if (document.visibilityState === "visible") void load(true);
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      window.clearInterval(poll);
      window.clearInterval(clock);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [load]);

  useEffect(() => {
    const url = `${API_BASE_URL}/api/staff/r/${encodeURIComponent(
      slug,
    )}/stream?token=${encodeURIComponent(token)}`;
    let source: EventSource | null = null;
    let reopen: number | null = null;
    let failures = 0;
    let disposed = false;

    const scheduleRefresh = () => {
      if (refreshTimer.current !== null) return;
      refreshTimer.current = window.setTimeout(() => {
        refreshTimer.current = null;
        void load(true);
      }, 350);
    };

    const connect = () => {
      if (disposed) return;
      const stream = new EventSource(url);
      source = stream;

      stream.onopen = () => {
        failures = 0;
        setLive("live");
        void load(true);
      };
      stream.onerror = () => {
        setLive("polling");
        failures += 1;
        // An expired token never recovers by itself, so the browser would
        // retry the 401 every 3 seconds forever. Stop it after a few tries and
        // try a fresh connection later; the 10-second poll keeps the board
        // correct while the stream is down.
        if (failures >= 3) {
          stream.close();
          if (source === stream) source = null;
          reopen = window.setTimeout(connect, 60_000);
        }
      };
      stream.addEventListener("ready", scheduleRefresh);
      stream.addEventListener("order.created", scheduleRefresh);
      stream.addEventListener("order.status", scheduleRefresh);
    };

    connect();

    return () => {
      disposed = true;
      if (reopen !== null) window.clearTimeout(reopen);
      if (refreshTimer.current !== null) window.clearTimeout(refreshTimer.current);
      source?.close();
    };
  }, [slug, token, load]);

  async function setStatus(
    order: KdsOrder,
    status: string,
    options?: { collectPayment?: boolean },
  ) {
    setBusyId(order.id);
    setError(null);
    try {
      await updateOrderStatus(token, order.id, status, options);
      setOrders((previous) =>
        previous.map((entry) =>
          entry.id === order.id
            ? { ...entry, status: status as KdsOrder["status"] }
            : entry,
        ),
      );
      await load(true);
    } catch (statusError) {
      setError(
        statusError instanceof Error
          ? statusError.message
          : "The status could not be changed.",
      );
    } finally {
      setBusyId(null);
    }
  }

  async function cancel(order: KdsOrder) {
    if (!window.confirm(`Cancel order #${order.order_number}?`)) return;
    await setStatus(order, "CANCELLED");
  }

  const counts = {
    all: orders.length,
    new: orders.filter((order) => order.status === "PENDING").length,
    cooking: orders.filter(
      (order) => order.status === "ACCEPTED" || order.status === "PREPARING",
    ).length,
    ready: orders.filter((order) => order.status === "READY").length,
  };

  const visible = orders.filter((order) => {
    if (filter === "new") return order.status === "PENDING";
    if (filter === "cooking") {
      return order.status === "ACCEPTED" || order.status === "PREPARING";
    }
    if (filter === "ready") return order.status === "READY";
    return true;
  });

  return (
    <div>
      <SectionHeader
        title="Kitchen display"
        hint={`Live via SSE, reconciled every 10 seconds · ${counts.new} new, ${counts.cooking} cooking, ${counts.ready} ready`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide ${
                live === "live"
                  ? "bg-emerald-50 text-emerald-700"
                  : live === "polling"
                    ? "bg-amber-50 text-amber-800"
                    : "bg-stone-100 text-stone-600"
              }`}
              title={live === "live" ? "SSE connected" : "Falling back to polling"}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  live === "live"
                    ? "bg-emerald-500"
                    : live === "polling"
                      ? "bg-amber-500"
                      : "bg-stone-400"
                }`}
              />
              {live === "live" ? "Live" : live === "polling" ? "Polling 10s" : "Connecting"}
            </span>
            <Button
              size="sm"
              variant={soundOn ? "secondary" : "ghost"}
              onClick={() => {
                const next = !soundOn;
                setSoundOn(next);
                soundRef.current = next;
                if (next) {
                  ensureAudio();
                  window.setTimeout(playChime, 80);
                }
              }}
              aria-pressed={soundOn}
            >
              {soundOn ? "Sound on" : "Sound off"}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
          </div>
        }
      />

      <div className="mb-4 flex flex-wrap gap-1.5">
        {FILTERS.map((option) => (
          <button
            key={option.id}
            type="button"
            aria-pressed={filter === option.id}
            onClick={() => setFilter(option.id)}
            className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
              filter === option.id
                ? "border-stone-900 bg-stone-900 text-white"
                : "border-stone-200 bg-white text-stone-600"
            }`}
          >
            {option.label}
            <span className="ml-1.5 opacity-70">{counts[option.id]}</span>
          </button>
        ))}
      </div>

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {loading && orders.length === 0 ? <Spinner label="Loading the pass…" /> : null}

      {!loading && visible.length === 0 ? (
        <Empty
          title="No active orders"
          hint={filter === "all" ? "New orders appear here automatically." : "Try another filter."}
        />
      ) : null}

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {visible.map((order) => {
          const next = NEXT_STATUS[order.status];
          const allergy = [
            ...new Set(order.lines.flatMap((line) => line.allergen_warnings)),
          ];
          const lactose = order.lines.some((line) =>
            line.dietary_tags.includes("LACTOSE_FREE"),
          );
          const lowSugar = order.lines.some((line) =>
            line.dietary_tags.some(
              (tag) => tag === "LOW_SUGAR" || tag === "DIABETIC_FRIENDLY",
            ),
          );
          const itemCount = order.lines.reduce((sum, line) => sum + line.quantity, 0);
          const isTakeaway = order.mode === "takeaway";
          const paid = order.payment_status === "PAID";
          const paymentPending = order.payment_status === "PENDING";
          const amountDue = formatNpr(order.amount_due_npr);
          const serveNow = next?.status === "SERVED";

          return (
            <Card
              key={order.id}
              className={`flex flex-col p-3.5 ${
                order.status === "PENDING"
                  ? "border-brand-400 ring-1 ring-brand-200"
                  : order.status === "READY"
                    ? "border-emerald-300"
                    : ""
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-lg font-black leading-tight text-stone-900">
                    {order.mode === "takeaway"
                      ? "Takeaway"
                      : (order.table_label ?? `Table ${order.table_number ?? "?"}`)}
                  </p>
                  <p className="text-[12px] text-stone-500">
                    #{order.order_number} · {itemCount} item{itemCount === 1 ? "" : "s"} ·{" "}
                    {minutesAgo(order.created_at, now)}
                  </p>
                  {order.mode === "takeaway" && order.table_number ? null : (
                    <p className="text-[11px] text-stone-400">
                      {order.mode === "takeaway" ? "Pickup counter" : `Table ${order.table_number}`}
                    </p>
                  )}
                  {isTakeaway ? (
                    <div className="mt-1.5 space-y-1">
                      <p className="text-[12px] font-semibold text-stone-700">
                        {order.customer_name ?? "Walk-in"}
                        {order.customer_phone ? ` · ${order.customer_phone}` : ""}
                      </p>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge
                          tone={
                            paid ? "success" : paymentPending ? "info" : "warn"
                          }
                        >
                          {paid
                            ? `Paid${order.payment_method ? ` · ${order.payment_method === "CASH_COUNTER" ? "Cash" : order.payment_method === "ESEWA" ? "eSewa" : order.payment_method === "KHALTI" ? "Khalti" : order.payment_method}` : ""}`
                            : paymentPending
                              ? "Payment pending"
                              : "Unpaid"}
                        </Badge>
                        <span className="text-[12px] font-bold text-stone-800">
                          {paid || paymentPending
                            ? `Total ${formatNpr(order.grand_total_npr)}`
                            : `Collect ${amountDue}`}
                        </span>
                      </div>
                    </div>
                  ) : null}
                </div>
                <Badge tone={STATUS_TONE[order.status] ?? "neutral"}>
                  {order.status}
                </Badge>
              </div>

              {allergy.length > 0 || lactose || lowSugar || order.notes ? (
                <div className="mt-2 space-y-1">
                  {allergy.length > 0 ? (
                    <p className="rounded-lg bg-red-600 px-2.5 py-1.5 text-[12px] font-bold uppercase tracking-wide text-white">
                      ⚠ Allergy — {allergy.join(", ")}
                    </p>
                  ) : null}
                  {lactose ? (
                    <p className="rounded-lg bg-amber-400 px-2.5 py-1.5 text-[12px] font-bold uppercase tracking-wide text-amber-950">
                      Lactose-free instruction
                    </p>
                  ) : null}
                  {lowSugar ? (
                    <p className="rounded-lg bg-amber-400 px-2.5 py-1.5 text-[12px] font-bold uppercase tracking-wide text-amber-950">
                      Low sugar / diabetic instruction
                    </p>
                  ) : null}
                  {order.notes ? (
                    <p className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-[12px] text-amber-900">
                      Order note: {order.notes}
                    </p>
                  ) : null}
                </div>
              ) : null}

              <ul className="mt-2 flex-1 divide-y divide-stone-100">
                {order.lines.map((line, index) => (
                  <li key={`${order.id}-${index}`} className="flex gap-2 py-2">
                    <span className="w-6 shrink-0 text-sm font-black text-brand-700">
                      {line.quantity}×
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-stone-900">
                        {line.name}
                      </p>
                      {line.modifiers.length > 0 ? (
                        <p className="text-[12px] text-stone-500">
                          {line.modifiers.join(" · ")}
                        </p>
                      ) : null}
                      <div className="mt-1 flex flex-wrap gap-1">
                        {lineInstructions(line).map((instruction) => (
                          <Badge key={instruction.label} tone={instruction.tone}>
                            {instruction.label}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>

              <div className="mt-2 flex items-center gap-2 border-t border-stone-100 pt-2.5">
                {next ? (
                  <Button
                    size="lg"
                    variant={order.status === "READY" ? "success" : "primary"}
                    className="flex-1"
                    loading={busyId === order.id}
                    disabled={serveNow && isTakeaway && paymentPending}
                    onClick={() => {
                      if (serveNow && isTakeaway && paymentPending) return;
                      if (serveNow && isTakeaway && !paid) {
                        if (
                          !window.confirm(
                            `Collect ${amountDue} in cash for takeaway #${order.order_number}?`,
                          )
                        ) {
                          return;
                        }
                        void setStatus(order, "SERVED", { collectPayment: true });
                        return;
                      }
                      void setStatus(order, next.status);
                    }}
                  >
                    {serveNow && isTakeaway && paymentPending
                      ? "Payment pending — settle in Bills"
                      : serveNow && isTakeaway && !paid
                        ? `Collect ${amountDue} & serve`
                        : next.label}
                  </Button>
                ) : null}
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void cancel(order)}
                  disabled={busyId === order.id}
                  aria-label={`Cancel order ${order.order_number}`}
                >
                  Cancel
                </Button>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
