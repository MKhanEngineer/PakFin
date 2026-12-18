"use client";

import * as React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Check,
  Copy,
  RefreshCw,
  Share2,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { Actions, Action } from "@/components/ui/actions";
import { Message, MessageContent } from "@/components/ui/message";
import { cn } from "@/lib/utils";

export function UserAvatar() {
  return (
    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-xs font-semibold text-slate-600">
      You
    </div>
  );
}

export function AssistantAvatar() {
  return (
    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-600 to-violet-600 text-white shadow-sm">
      <Sparkles className="h-4 w-4" />
    </div>
  );
}

export function AiActions({
  onRetry,
  onLike,
  onDislike,
  onCopy,
  onShare,
  feedback,
  copied,
  shared,
  disabled,
}: {
  onRetry: () => void;
  onLike: () => void;
  onDislike: () => void;
  onCopy: () => void;
  onShare: () => void;
  feedback?: "like" | "dislike" | null;
  copied?: boolean;
  shared?: boolean;
  disabled?: boolean;
}) {
  return (
    <Actions className="mt-1 pl-1">
      <Action label="Retry" onClick={onRetry} disabled={disabled}>
        <RefreshCw className="h-3.5 w-3.5" />
      </Action>
      <Action label="Like" onClick={onLike} active={feedback === "like"} disabled={disabled}>
        <ThumbsUp className="h-3.5 w-3.5" />
      </Action>
      <Action label="Dislike" onClick={onDislike} active={feedback === "dislike"} disabled={disabled}>
        <ThumbsDown className="h-3.5 w-3.5" />
      </Action>
      <Action label={copied ? "Copied" : "Copy"} onClick={onCopy}>
        {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
      </Action>
      <Action label={shared ? "Share summary copied" : "Share"} onClick={onShare}>
        {shared ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Share2 className="h-3.5 w-3.5" />}
      </Action>
    </Actions>
  );
}

export function AssistantMessage({
  content,
  onRetry,
  onLike,
  onDislike,
  onCopy,
  onShare,
  feedback,
  copied,
  shared,
  disabled,
  footer,
}: {
  content: string;
  onRetry: () => void;
  onLike: () => void;
  onDislike: () => void;
  onCopy: () => void;
  onShare: () => void;
  feedback?: "like" | "dislike" | null;
  copied?: boolean;
  shared?: boolean;
  disabled?: boolean;
  footer?: React.ReactNode;
}) {
  return (
    <Message role="assistant">
      <AssistantAvatar />
      <div className="flex min-w-0 flex-1 flex-col">
        <MessageContent role="assistant">
          <div className="pakfin-markdown">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
          </div>
        </MessageContent>
        <AiActions
          onRetry={onRetry}
          onLike={onLike}
          onDislike={onDislike}
          onCopy={onCopy}
          onShare={onShare}
          feedback={feedback}
          copied={copied}
          shared={shared}
          disabled={disabled}
        />
        {footer}
      </div>
    </Message>
  );
}

export function UserMessage({ content }: { content: string }) {
  return (
    <Message role="user">
      <UserAvatar />
      <MessageContent role="user" className="whitespace-pre-wrap">
        {content}
      </MessageContent>
    </Message>
  );
}

export function TraceDrawer({
  toolNames,
  sources,
  modelCalls,
  latencyS,
  className,
}: {
  toolNames: string[];
  sources: string[];
  modelCalls: number;
  latencyS: number;
  className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  return (
    <div className={cn("mt-2 max-w-[92%] pl-11", className)}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex items-center gap-1.5 text-xs font-medium text-slate-500 transition-colors hover:text-blue-600"
      >
        <span className={cn("inline-block transition-transform", open && "rotate-90")}>▸</span>
        Sources &amp; Trace
      </button>
      {open && (
        <div className="mt-2 space-y-2 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs text-slate-600">
          <div className="flex flex-wrap gap-x-4 gap-y-1">
            <span>Latency: <strong className="text-slate-800">{latencyS.toFixed(2)}s</strong></span>
            <span>Model calls: <strong className="text-slate-800">{modelCalls}</strong></span>
          </div>
          <div>
            <span className="font-semibold text-slate-700">Tools:</span>{" "}
            {toolNames.length ? toolNames.join(", ") : "none"}
          </div>
          <div>
            <span className="font-semibold text-slate-700">Sources:</span>
            {sources.length ? (
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {sources.map((src) => (
                  <li key={src} className="break-words">{src}</li>
                ))}
              </ul>
            ) : (
              <span> none</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
