import type { Metadata } from "next";
import { RoleView } from "@/components/RoleView";

export const metadata: Metadata = { title: "A role", robots: { index: false } };
export default function Page() { return <RoleView />; }
