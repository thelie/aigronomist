import Link from "next/link";
import { auth } from "@/auth";
import { redirect } from "next/navigation";

export default async function AppLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const session = await auth();
  if (!session) redirect("/login");

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center justify-between border-b bg-white px-4 py-3">
        <Link href="/dashboard" className="text-lg font-semibold text-green-700">
          Aigronomist
        </Link>
        <nav className="flex gap-4 text-sm">
          <Link href="/map" className="text-gray-600 hover:text-green-700">
            Map
          </Link>
          <Link href="/dashboard" className="text-gray-600 hover:text-green-700">
            Dashboard
          </Link>
        </nav>
        <span className="text-sm text-gray-500">{session.user?.email}</span>
      </header>
      <main className="flex-1 overflow-hidden">{children}</main>
    </div>
  );
}
