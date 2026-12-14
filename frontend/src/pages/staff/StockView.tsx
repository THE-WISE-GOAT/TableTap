import { useCallback, useEffect, useMemo, useState } from "react";
import { fetchStock, setItemAvailability, type StockItem } from "./staffApi";
import { formatNpr } from "../../lib/money";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorNote,
  SectionHeader,
  Spinner,
  Toggle,
  inputClass,
} from "./ui";

export function StockView({ token, slug }: { token: string; slug: string }) {
  const [items, setItems] = useState<StockItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [query, setQuery] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await fetchStock(token, slug));
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error ? loadError.message : "Could not load stock.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug]);

  useEffect(() => {
    void load();
  }, [load]);

  async function toggle(item: StockItem) {
    setBusyId(item.id);
    setError(null);
    const next = !item.is_available;
    setItems((previous) =>
      previous.map((entry) =>
        entry.id === item.id ? { ...entry, is_available: next } : entry,
      ),
    );
    try {
      await setItemAvailability(token, slug, item.id, next);
    } catch (toggleError) {
      setItems((previous) =>
        previous.map((entry) =>
          entry.id === item.id ? { ...entry, is_available: !next } : entry,
        ),
      );
      setError(
        toggleError instanceof Error
          ? toggleError.message
          : "The dish could not be updated.",
      );
    } finally {
      setBusyId(null);
    }
  }

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return items;
    return items.filter((item) =>
      [item.name, item.name_ne ?? "", item.category_name]
        .join(" ")
        .toLowerCase()
        .includes(needle),
    );
  }, [items, query]);

  const soldOut = items.filter((item) => !item.is_available).length;

  return (
    <div>
      <SectionHeader
        title="Stock"
        hint={`${items.length} dishes · ${soldOut} sold out`}
        actions={
          <Button size="sm" variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      <div className="mb-4 max-w-sm">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search dishes…"
          className={inputClass}
          aria-label="Search dishes"
        />
      </div>

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {loading && items.length === 0 ? <Spinner label="Loading dishes…" /> : null}
      {!loading && filtered.length === 0 ? (
        <Empty title="No dishes match" hint="Clear the search to see the full menu." />
      ) : null}

      <Card className="divide-y divide-stone-100">
        {filtered.map((item) => (
          <div
            key={item.id}
            className="flex items-center gap-3 px-4 py-3"
          >
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-stone-900">
                {item.name}
                {item.name_ne ? (
                  <span className="ml-2 font-normal text-stone-400">{item.name_ne}</span>
                ) : null}
              </p>
              <p className="text-[12px] text-stone-500">
                {item.category_name} · {formatNpr(item.base_price_npr)}
              </p>
            </div>

            <Badge tone={item.is_available ? "success" : "danger"}>
              {item.is_available ? "Available" : "Sold out"}
            </Badge>
            <Toggle
              checked={item.is_available}
              onChange={() => void toggle(item)}
              label={`${item.name} availability`}
              disabled={busyId === item.id}
            />
          </div>
        ))}
      </Card>

      <p className="mt-3 text-[12px] text-stone-400">
        Sold-out dishes disappear from the diner menu immediately; open carts keep
        the price they already quoted.
      </p>
    </div>
  );
}
