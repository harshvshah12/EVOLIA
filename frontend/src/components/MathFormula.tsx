import React, { useMemo } from 'react';
import katex from 'katex';

export const MathFormula: React.FC<{
  tex: string;
  display?: boolean;
  label?: string;
  equationNumber?: string | number;
  className?: string;
}> = ({ tex, display = true, label, equationNumber, className = '' }) => {
  const html = useMemo(() => {
    try {
      return katex.renderToString(tex, {
        displayMode: display,
        throwOnError: false,
        strict: false,
      });
    } catch {
      return tex;
    }
  }, [tex, display]);

  if (!display) {
    return (
      <span
        className={`inline-block align-middle text-cyan-200 ${className}`}
        dangerouslySetInnerHTML={{ __html: html }}
      />
    );
  }

  return (
    <div
      className={`rounded-xl bg-[#0F1218] border border-[#252B37] px-4 py-3 flex items-center justify-between gap-4 overflow-x-auto ${className}`}
    >
      <div className="min-w-0 flex-1">
        {label && (
          <div className="text-[10px] uppercase tracking-wider text-cyan-400 font-semibold mb-1">
            {label}
          </div>
        )}
        <div
          className="text-sm text-slate-100 katex-formula-render"
          dangerouslySetInnerHTML={{ __html: html }}
        />
      </div>
      {equationNumber !== undefined && (
        <span className="text-xs font-mono-num text-slate-400 shrink-0">({equationNumber})</span>
      )}
    </div>
  );
};
