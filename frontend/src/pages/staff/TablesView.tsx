import { useCallback, useEffect, useState } from "react";
import {
  createTable,
  fetchQrBlob,
  fetchTables,
  saveBlob,
  updateTable,
  type RestaurantTable,
} from "./staffApi";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorNote,
  Field,
  Modal,
  SectionHeader,
  Spinner,
  inputClass,
} from "./ui";

export function TablesView({
  token,
  slug,
  restaurantName,
}: {
  token: string;
  slug: string;
  restaurantName: string;
}) {
  const [tables, setTables] = useState<RestaurantTable[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [number, setNumber] = useState("");
  const [label, setLabel] = useState("");
  const [creating, setCreating] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [qrTarget, setQrTarget] = useState<RestaurantTable | null>(null);
  const [qrUrls, setQrUrls] = useState<{ svg: string; png: string } | null>(null);
  const [qrError, setQrError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setTables(await fetchTables(token, slug));
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : "Could not load tables.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!qrTarget) {
      setQrUrls(null);
      return;
    }
    let active = true;
    const urls: string[] = [];
    setQrUrls(null);
    setQrError(null);

    void (async () => {
      try {
        const [svg, png] = await Promise.all([
          fetchQrBlob(token, slug, qrTarget.id, "svg"),
          fetchQrBlob(token, slug, qrTarget.id, "png"),
        ]);
        if (!active) return;
        const svgUrl = URL.createObjectURL(svg);
        const pngUrl = URL.createObjectURL(png);
        urls.push(svgUrl, pngUrl);
        setQrUrls({ svg: svgUrl, png: pngUrl });
      } catch (fetchError) {
        if (active) {
          setQrError(
            fetchError instanceof Error
              ? fetchError.message
              : "The QR code could not be generated.",
          );
        }
      }
    })();

    return () => {
      active = false;
      urls.forEach((url) => URL.revokeObjectURL(url));
    };
  }, [qrTarget, token, slug]);

  async function addTable() {
    if (!number.trim()) return;
    setCreating(true);
    setError(null);
    try {
      const table = await createTable(token, slug, {
        table_number: number.trim(),
        label: label.trim() || null,
      });
      setNumber("");
      setLabel("");
      await load();
      setQrTarget(table);
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "The table could not be added.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function toggle(table: RestaurantTable) {
    setBusyId(table.id);
    setError(null);
    try {
      const updated = await updateTable(token, slug, table.id, {
        is_active: !table.is_active,
      });
      setTables((previous) =>
        previous.map((entry) => (entry.id === table.id ? updated : entry)),
      );
    } catch (toggleError) {
      setError(
        toggleError instanceof Error
          ? toggleError.message
          : "The table could not be updated.",
      );
    } finally {
      setBusyId(null);
    }
  }

  async function download(table: RestaurantTable, format: "svg" | "png") {
    setBusyId(table.id);
    setError(null);
    try {
      const blob = await fetchQrBlob(token, slug, table.id, format);
      saveBlob(blob, `${slug}-table-${table.table_number}.${format}`);
    } catch (downloadError) {
      setError(
        downloadError instanceof Error
          ? downloadError.message
          : "The QR file could not be downloaded.",
      );
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div>
      <SectionHeader
        title="Tables & QR"
        hint="Every card encodes this table's private token — print the card, not the URL."
      />

      <Card className="mb-4 p-4">
        <div className="grid gap-3 sm:grid-cols-[140px_1fr_auto] sm:items-end">
          <Field label="Table number">
            <input
              value={number}
              onChange={(event) => setNumber(event.target.value.toUpperCase())}
              placeholder="07"
              maxLength={16}
              className={inputClass}
            />
          </Field>
          <Field label="Label (optional)">
            <input
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="Rooftop 7"
              maxLength={60}
              className={inputClass}
            />
          </Field>
          <Button
            onClick={() => void addTable()}
            loading={creating}
            disabled={!number.trim()}
          >
            Add table
          </Button>
        </div>
      </Card>

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {loading && tables.length === 0 ? <Spinner label="Loading tables…" /> : null}
      {!loading && tables.length === 0 ? (
        <Empty title="No tables yet" hint="Add the first table number above." />
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {tables.map((table) => (
          <Card
            key={table.id}
            className={`flex flex-col p-4 ${
              table.is_takeaway
                ? "border-accent-600/30 bg-gradient-to-br from-accent-600/[0.04] to-transparent"
                : ""
            }`}
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="flex items-center gap-1.5 text-2xl font-black leading-none">
                  {table.is_takeaway ? (
                    <>
                      <svg viewBox="0 0 20 20" className="h-5 w-5 text-accent-600" fill="none" aria-hidden="true">
                        <path d="M4 7h12l-1.2 9H5.2L4 7Zm2.2 0V5.2a3.8 3.8 0 1 1 7.6 0V7" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                      TA
                    </>
                  ) : (
                    table.table_number
                  )}
                </p>
                <p className="mt-1 text-xs text-stone-500">
                  {table.label ?? `Table ${table.table_number}`}
                </p>
              </div>
              <div className="flex flex-col items-end gap-1">
                <Badge tone={table.is_active ? "success" : "neutral"}>
                  {table.is_active ? "Active" : "Out of service"}
                </Badge>
                {table.is_takeaway ? <Badge tone="info">Takeaway</Badge> : null}
              </div>
            </div>

            <p className="mt-3 truncate rounded-lg bg-stone-50 px-2 py-1 font-mono text-[11px] text-stone-500">
              {table.customer_url}
            </p>

            <div className="mt-3 flex flex-wrap items-center gap-1.5">
              <Button size="sm" onClick={() => setQrTarget(table)}>
                QR card
              </Button>
              <Button
                size="sm"
                variant="secondary"
                loading={busyId === table.id}
                onClick={() => void download(table, "svg")}
              >
                SVG
              </Button>
              <Button
                size="sm"
                variant="secondary"
                loading={busyId === table.id}
                onClick={() => void download(table, "png")}
              >
                PNG
              </Button>
              <button
                type="button"
                onClick={() => void toggle(table)}
                className="ml-auto text-[12px] font-semibold text-stone-500 underline"
              >
                {table.is_active ? "Take out of service" : "Return to service"}
              </button>
            </div>
          </Card>
        ))}
      </div>

      <Modal
        open={Boolean(qrTarget)}
        onClose={() => setQrTarget(null)}
        title={
          qrTarget?.is_takeaway
            ? "QR card · takeaway counter"
            : `QR card · table ${qrTarget?.table_number ?? ""}`
        }
        subtitle="Print at 90 × 120 mm, or download the vector for a print shop."
        footer={
          <div className="flex flex-wrap items-center justify-end gap-2">
            <Button
              variant="secondary"
              onClick={async () => {
                if (!qrTarget) return;
                const blob = await fetchQrBlob(token, slug, qrTarget.id, "svg");
                saveBlob(blob, `${slug}-table-${qrTarget.table_number}.svg`);
              }}
              disabled={!qrUrls}
            >
              Download SVG
            </Button>
            <Button
              variant="secondary"
              onClick={async () => {
                if (!qrTarget) return;
                const blob = await fetchQrBlob(token, slug, qrTarget.id, "png");
                saveBlob(blob, `${slug}-table-${qrTarget.table_number}.png`);
              }}
              disabled={!qrUrls}
            >
              Download PNG
            </Button>
            <Button onClick={() => window.print()} disabled={!qrUrls}>
              Print card
            </Button>
          </div>
        }
      >
        {qrError ? <ErrorNote message={qrError} /> : null}
        {!qrUrls && !qrError ? <Spinner label="Rendering QR…" /> : null}

        {qrUrls && qrTarget ? (
          <div className="print-card mx-auto w-full max-w-[320px] rounded-2xl border border-stone-200 bg-white p-6 text-center shadow-sm">
            <p className="text-[11px] font-bold uppercase tracking-[0.28em] text-brand-700">
              TableTap
            </p>
            <p className="mt-1 text-base font-bold text-stone-900">{restaurantName}</p>
            <p className="text-[12px] text-stone-500">Scan to order & pay</p>
            <img
              src={qrUrls.svg}
              alt={`QR code for table ${qrTarget.table_number}`}
              className="mx-auto mt-4 aspect-square w-full max-w-[220px]"
            />
            <p className="mt-3 text-3xl font-black text-stone-900">
              {qrTarget.label ?? `Table ${qrTarget.table_number}`}
            </p>
            <p className="text-[12px] font-medium text-stone-500">
              Table {qrTarget.table_number}
            </p>
            <p className="mt-2 text-[10px] leading-relaxed text-stone-400">
              Point your camera at the code, then order and pay from your phone.
            </p>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
