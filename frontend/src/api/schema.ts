import type { components } from "./types";

// Shorthand for backend schemas: Schema<"DomainOut">
export type Schema<K extends keyof components["schemas"]> = components["schemas"][K];
