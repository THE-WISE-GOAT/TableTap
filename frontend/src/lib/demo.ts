/**
 * Demo-only helpers.
 *
 * The seeded logins appear as one-tap chips only in a development build or when
 * `VITE_DEMO_MODE=true` is set at build time. Production builds show nothing.
 */

export const DEMO_MODE =
  import.meta.env.DEV || import.meta.env.VITE_DEMO_MODE === "true";

export type DemoRestaurant = {
  slug: string;
  label: string;
  template: string;
  admin: { email: string; password: string };
  staff: { email: string; password: string };
};

export const DEMO_RESTAURANTS: DemoRestaurant[] = [
  {
    slug: "himalayan-spice",
    label: "Himalayan Thakali Ghar",
    template: "Thakali Kitchen",
    admin: { email: "admin@himalayanspice.test", password: "Admin@123" },
    staff: { email: "staff@himalayanspice.test", password: "Staff@123" },
  },
  {
    slug: "lumbini-khaja-ghar",
    label: "Lumbini Bakehouse & Cafe",
    template: "Cafe & Bakery",
    admin: { email: "admin@lumbinikhajaghar.test", password: "Lumbini@123" },
    staff: {
      email: "staff@lumbinikhajaghar.test",
      password: "LumbiniStaff@123",
    },
  },
  {
    slug: "superrestro",
    label: "SuperRestro Burger Co.",
    template: "Fast Food",
    admin: { email: "admin@superrestro.test", password: "SuperRestro@123" },
    staff: { email: "staff@superrestro.test", password: "SandboxStaff@123" },
  },
];

export const SUPERADMIN_DEMO = {
  email: "superadmin@tabletap.test",
  password: "SuperAdmin@123",
};

export function demoRestaurant(slug: string): DemoRestaurant | undefined {
  return DEMO_RESTAURANTS.find((item) => item.slug === slug);
}
