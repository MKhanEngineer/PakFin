"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export function Conversation({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn("flex flex-col gap-6", className)}>{children}</div>
  );
}

export function ConversationContent({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn("mx-auto flex w-full max-w-3xl flex-col gap-7", className)}>
      {children}
    </div>
  );
}
