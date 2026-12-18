"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export function Message({
  role,
  className,
  children,
}: {
  role: "user" | "assistant";
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "flex w-full items-start gap-3",
        role === "user" ? "flex-row-reverse" : "flex-row",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function MessageContent({
  role,
  className,
  children,
}: {
  role: "user" | "assistant";
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "min-w-0 text-[15px] leading-relaxed",
        role === "user"
          ? "max-w-[85%] rounded-3xl rounded-tr-md bg-gradient-to-br from-blue-600 to-violet-600 px-4 py-2.5 text-white shadow-sm"
          : "max-w-[92%] rounded-3xl rounded-tl-md border border-slate-200 bg-white px-4 py-3 text-slate-800 shadow-[0_2px_10px_rgba(15,23,42,0.04)]",
        className,
      )}
    >
      {children}
    </div>
  );
}
