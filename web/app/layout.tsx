import "./globals.css";
import type { Metadata, Viewport } from "next";
import { Shell } from "@/components/Shell";
import { Site } from "@/components/Site";
import { meta } from "@/lib/build";
import { fontClasses } from "./fonts";

export const viewport: Viewport = { themeColor: "#274C56" };

const description = "Open data roles in Europe, ranked by how much of the stack you already know, with the sentence in the ad behind every requirement.";
export const metadata: Metadata = {
  title: { default: "Job Market Intelligence: data roles that fit your skills", template: "%s · Job Market Intelligence" },
  description,
  openGraph: { title: "Job Market Intelligence", description, type: "website" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={fontClasses}>
      <body><Site><Shell meta={meta()}>{children}</Shell></Site></body>
    </html>
  );
}
