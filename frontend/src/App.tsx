import { Link, Route, Routes } from "react-router-dom";
import { AdminApp } from "./pages/admin/AdminApp";
import { CustomerMenuPage } from "./pages/customer/CustomerMenuPage";
import { PaymentReturnPage } from "./pages/customer/PaymentReturnPage";
import { StaffApp } from "./pages/staff/StaffApp";

function Home() {
  return (
    <main className="mx-auto max-w-lg px-4 py-16">
      <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
        TableTap
      </p>
      <h1 className="mt-2 text-3xl font-bold">QR ordering for Nepali restaurants</h1>
      <p className="mt-3 text-sm text-stone-600">
        Demo tenant{" "}
        <code className="rounded bg-stone-100 px-1">himalayan-spice</code>. Table
        links carry the table&apos;s QR token;{" "}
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
      </div>
    </main>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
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
