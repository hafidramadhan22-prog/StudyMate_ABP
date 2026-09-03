import { CalendarDays } from "lucide-react";
import { useState } from "react";

interface BrandLogoProps {
  compact?: boolean;
  inverse?: boolean;
}

export function BrandLogo({ compact = false, inverse = false }: BrandLogoProps) {
  const [loaded, setLoaded] = useState(false);
  const [failed, setFailed] = useState(false);

  return (
    <div className="flex min-w-0 items-center gap-3">
      {!failed && (
        <img
          src="/brand/telkom-university-logo.svg"
          alt="Telkom University"
          className={`${loaded ? "block" : "hidden"} h-9 w-auto max-w-36 object-contain`}
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
        />
      )}
      {!loaded && (
        <span
          className={`relative grid h-10 w-10 shrink-0 place-items-center overflow-hidden rounded-lg ${inverse ? "bg-white/15 text-white ring-1 ring-white/10" : "bg-primary text-white"}`}
          aria-hidden="true"
        >
          <span className="absolute -right-2 -top-2 h-5 w-5 rounded-full bg-white/15" />
          <CalendarDays size={21} strokeWidth={2.2} />
        </span>
      )}
      {!compact && (
        <span className="min-w-0">
          <span
            className={`block truncate text-sm font-black tracking-[0.07em] ${inverse ? "text-white" : "text-ink"}`}
          >
            SiTa
          </span>
          <span
            className={`block truncate text-[11px] font-medium ${inverse ? "text-white/70" : "text-muted"}`}
          >
            Telkom University
          </span>
        </span>
      )}
    </div>
  );
}
