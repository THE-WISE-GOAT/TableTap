import { Link, Navigate, Route, Routes } from "react-router-dom";
import { currentTenantSlug } from "./lib/tenantHost";
import { AdminApp } from "./pages/admin/AdminApp";
import { CustomerMenuPage } from "./pages/customer/CustomerMenuPage";
import { PaymentReturnPage } from "./pages/customer/PaymentReturnPage";
import { StaffApp } from "./pages/staff/StaffApp";
import { SuperadminApp } from "./pages/superadmin/SuperadminApp";
import { SuperadminLoginPage } from "./pages/superadmin/SuperadminLoginPage";

function Home() {
  return (
    <main className="mx-auto max-w-lg px-4 py-16">
      <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
        TableTap
      </p>
      <h1 className="mt-2 text-3xl font-bold">QR ordering for Nepali restaurants</h1>
      <p className="mt-3 text-sm text-stone-600">
        Each restaurant answers on its own subdomain. The demo tenant is{" "}
        <code className="rounded bg-stone-100 px-1">himalayan-spice</code>.
        Table links carry the table&apos;s QR token;{" "}
        <code className="rounded bg-stone-100 px-1">python seed.py</code> prints
        one per table. The takeaway menu needs no token.
      </p>
      <div className="mt-6 flex flex-wrap gap-3 text-sm">
        <Link
          to="/r/himalayan-spice/takeaway"
          className="rounded-xl bg-brand-600 px-4 py-2.5 font-semibold text-white"
        >
          Takeaway menu
        </Link>
        <Link
          to="/superadmin/login"
          className="rounded-xl border border-stone-300 px-4 py-2.5 font-semibold text-stone-700"
        >
          Superadmin console
        </Link>
      </div>
    </main>
  );
}

/** Unknown tenant host: usually a deleted or renamed restaurant. */
function TenantNotFound({ slug }: { slug: string }) {
  return (
    <main className="mx-auto max-w-lg px-4 py-16">
      <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
        TableTap
      </p>
      <h1 className="mt-2 text-2xl font-bold">Restaurant not found</h1>
      <p className="mt-2 text-sm text-stone-600">
        No active restaurant uses <code className="rounded bg-stone-100 px-1">{slug}</code>.
        Check the web address, or ask the restaurant for a new QR card.
      </p>
    </main>
  );
}

export default function App() {
  // A tenant subdomain already names the restaurant: /t/05, /takeaway, /admin
  // and /staff all belong to it. The platform host keeps the path-based routes.
  const tenantSlug = currentTenantSlug();

  if (tenantSlug) {
    return (
      <Routes>
        <Route path="/" element={<Navigate to="/takeaway" replace />} />
        <Route
          path="/t/:tableCode"
          element={<CustomerMenuPage mode="dine_in" slug={tenantSlug} />}
        />
        <Route
          path="/takeaway"
          element={<CustomerMenuPage mode="takeaway" slug={tenantSlug} />}
        />
        <Route path="/admin" element={<AdminApp slug={tenantSlug} />} />
        <Route path="/staff" element={<StaffApp slug={tenantSlug} />} />
        <Route
          path="/payment/success/:billId?"
          element={<PaymentReturnPage outcome="success" />}
        />
        <Route
          path="/payment/failure/:billId?"
          element={<PaymentReturnPage outcome="failure" />}
        />
        <Route path="*" element={<TenantNotFound slug={tenantSlug} />} />
      </Routes>
    );
  }

  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/superadmin" element={<SuperadminApp />} />
      <Route path="/superadmin/login" element={<SuperadminLoginPage />} />
      <Route
        path="/r/:slug/t/:tableCode"
        element={<CustomerMenuPage mode="dine_in" />}
      />
      <Route
        path="/r/:slug/takeaway"
        element={<CustomerMenuPage mode="takeaway" />}
      />
      <Route path="/staff/:slug" element={<StaffApp />} />
      <Route path="/admin/:slug" element={<AdminApp />} />
      {/* The bill id comes from the path: both gateways append their own
          "?data="/"?pidx=" to the return URL and would mangle a query string. */}
      <Route
        path="/payment/success/:billId?"
        element={<PaymentReturnPage outcome="success" />}
      />
      <Route
        path="/payment/failure/:billId?"
        element={<PaymentReturnPage outcome="failure" />}
      />
      <Route
        path="*"
        element={
          <main className="mx-auto max-w-lg px-4 py-16">
            <h1 className="text-2xl font-bold">Page not found</h1>
            <Link to="/" className="mt-4 inline-block text-brand-700 underline">
              Back to start
            </Link>
          </main>
        }
      />
    </Routes>
  );
}
