import type { Metadata } from "next";
import { Market } from "@/components/Market";

export const metadata: Metadata = {
  title: "What to learn, and where",
  description: "Which skill would open the most data roles for you, what employers ask for, and where English is enough.",
};
export default function Page() { return <Market />; }
