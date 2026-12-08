import { z } from "zod";

// Mirrors backend validation (app/modules/auth/schemas.py, mailboxes/rules.py).
export const password = z
  .string()
  .min(10, "Use at least 10 characters.")
  .refine((v) => !/^\d+$/.test(v) && !/^[a-zA-Z]+$/.test(v), "Mix letters with numbers or symbols.");

export const email = z.string().trim().email("Enter a valid email address.");

export const domainName = z
  .string()
  .trim()
  .min(3, "Enter a domain such as example.co.ke")
  .refine((v) => /^[^\s/]+\.[^\s/]+$/.test(v.replace(/^https?:\/\//, "").replace(/\/.*$/, "")),
    "Enter a domain such as example.co.ke");

export const localPart = z
  .string()
  .trim()
  .toLowerCase()
  .regex(/^[a-z0-9](?:[a-z0-9._+-]{0,62}[a-z0-9])?$/, "Use letters, numbers, dots, dashes or underscores.")
  .refine((v) => !v.includes(".."), "Two dots in a row are not allowed.");
