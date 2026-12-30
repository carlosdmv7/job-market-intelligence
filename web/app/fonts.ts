import { Archivo, IBM_Plex_Mono, Public_Sans } from "next/font/google";

const display = Archivo({ subsets: ["latin"], variable: "--f-display", weight: ["600", "700"] });
const body = Public_Sans({ subsets: ["latin"], variable: "--f-body", weight: ["400", "600"] });
const mono = IBM_Plex_Mono({ subsets: ["latin"], variable: "--f-mono", weight: ["500"], preload: false });

export const fontClasses = `${display.variable} ${body.variable} ${mono.variable}`;
