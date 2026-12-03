import React, { useState } from 'react';
import { Send, Mic, MicOff, Terminal, ShieldCheck, Database } from 'lucide-react';
import { evoliaApi } from '../api/client';

interface Message {
  role: 'user' | 'assistant';
  text: string;
  model?: string;
  latency_ms?: number;
  tick_observed?: number;
  grounded?: boolean;
  tool_calls?: Array<{ tool: string; args: Record<string, any>; preview: string }>;
}

const SUGGESTED_QUESTIONS = [
  'Who is the most intelligent organism right now and what has it learned?',
  'What are the active species lineages and have any species become extinct?',
  'Which inventions have been discovered and which spread the fastest?',
  'Are organisms forming persistent communities or cooperative relationships?',
  'How has communication convention convergence changed so far?',
  'What might happen to the population over the next 200 ticks?',
];

export const AiObservationConsole: React.FC<{ geminiConfigured: boolean; geminiModel: string }> = ({
  geminiConfigured,
  geminiModel,
}) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);

  const sendQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || loading) return;
    setMessages((prev) => [...prev, { role: 'user', text: trimmed }]);
    setInput('');
    setLoading(true);
    try {
      const res = await evoliaApi.askAi(trimmed);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.answer,
          model: res.model,
          latency_ms: res.latency_ms,
          tick_observed: res.tick_observed,
          grounded: res.grounded,
          tool_calls: res.tool_calls,
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: `Observation error: ${err?.message || 'Request failed'}` },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const toggleVoiceInput = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setMessages((prev) => [
        ...prev,
        { role: 'assistant', text: 'Web Speech API voice recognition is unavailable in this browser. Type your query directly.' },
      ]);
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    const recog = new SpeechRecognition();
    recog.lang = 'en-US';
    recog.interimResults = false;
    setListening(true);
    recog.onresult = (ev: any) => {
      const transcript = ev.results?.[0]?.[0]?.transcript || '';
      setListening(false);
      if (transcript) {
        sendQuestion(transcript);
      }
    };
    recog.onerror = () => setListening(false);
    recog.onend = () => setListening(false);
    recog.start();
  };

  return (
    <div className="h-full flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
        <div>
          <h2 className="text-lg font-semibold tracking-tight text-slate-100">
            AI Observation Console
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Grounded scientific interrogation via Google Gemini using 13 read-only simulation tools.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono-num">
          <span
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded border ${
              geminiConfigured
                ? 'border-teal-500/40 bg-teal-500/10 text-teal-300'
                : 'border-amber-500/40 bg-amber-500/10 text-amber-300'
            }`}
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            {geminiConfigured ? `Connected: ${geminiModel}` : 'API Key Missing'}
          </span>
          <span className="px-2.5 py-1 rounded border border-[#2A2F3A] bg-[#14171D] text-slate-300">
            READ-ONLY OBSERVER
          </span>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            onClick={() => sendQuestion(q)}
            disabled={loading}
            className="text-xs text-left px-3 py-1.5 rounded-lg bg-[#181B21] border border-[#2A2F3A] text-slate-300 hover:border-cyan-500/60 hover:text-cyan-200 transition-colors"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="flex-1 min-h-[340px] overflow-y-auto bg-[#14171D] border border-[#2A2F3A] rounded-xl p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto py-12">
            <Terminal className="w-8 h-8 text-cyan-400 mb-3" />
            <h3 className="text-base font-medium text-slate-200">
              Query the live simulation record
            </h3>
            <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">
              Every factual response executes read-only tool calls against live organisms, genomes,
              inventions, relationships, and evolutionary events. Predictions are labeled explicitly.
            </p>
          </div>
        ) : (
          messages.map((m, idx) => (
            <div
              key={idx}
              className={`rounded-xl p-4 border ${
                m.role === 'user'
                  ? 'bg-[#1C212B] border-cyan-500/30 ml-8'
                  : 'bg-[#181B21] border-[#2A2F3A] mr-8'
              }`}
            >
              <div className="flex items-center justify-between text-xs text-slate-400 mb-1.5">
                <span className="font-mono-num uppercase tracking-wider">
                  {m.role === 'user' ? 'Observer Query' : `Gemini Assistant (${m.model || 'gemini'})`}
                </span>
                {m.role === 'assistant' && m.tick_observed !== undefined && (
                  <span className="font-mono-num text-teal-300">
                    Tick {m.tick_observed} · {m.latency_ms}ms · {m.tool_calls?.length || 0} tools
                  </span>
                )}
              </div>
              <div className="text-sm text-slate-100 whitespace-pre-wrap leading-relaxed">
                {m.text}
              </div>

              {m.tool_calls && m.tool_calls.length > 0 && (
                <details className="mt-3 pt-2.5 border-t border-[#262B35]">
                  <summary className="cursor-pointer text-xs text-cyan-300 flex items-center gap-1.5 font-mono-num">
                    <Database className="w-3.5 h-3.5" />
                    Inspect {m.tool_calls.length} Read-Only Simulation Tool Calls
                  </summary>
                  <div className="mt-2 space-y-2">
                    {m.tool_calls.map((tc, tIdx) => (
                      <div key={tIdx} className="p-2.5 rounded bg-[#111318] border border-[#262B35] text-xs font-mono-num">
                        <div className="text-teal-300">{tc.tool}({JSON.stringify(tc.args)})</div>
                        <div className="text-slate-400 mt-1 truncate">{tc.preview}</div>
                      </div>
                    ))}
                  </div>
                </details>
              )}
            </div>
          ))
        )}
        {loading && (
          <div className="p-4 rounded-xl bg-[#181B21] border border-[#2A2F3A] mr-8 space-y-2">
            <div className="h-3 w-36 bg-[#262B35] rounded animate-pulse" />
            <div className="h-4 w-full bg-[#262B35] rounded animate-pulse" />
            <div className="h-4 w-3/4 bg-[#262B35] rounded animate-pulse" />
          </div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendQuestion(input);
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about organisms, species extinctions, neural learning, inventions, or communities..."
          className="flex-1 px-4 py-3 rounded-xl bg-[#181B21] border border-[#2A2F3A] text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-500"
        />
        <button
          type="button"
          onClick={toggleVoiceInput}
          title="Voice query"
          className={`px-3.5 py-3 rounded-xl border transition-colors ${
            listening
              ? 'bg-rose-500/20 border-rose-500 text-rose-300'
              : 'bg-[#181B21] border-[#2A2F3A] text-slate-300 hover:border-cyan-500/60'
          }`}
        >
          {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
        </button>
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="px-5 py-3 rounded-xl bg-cyan-500 text-[#0B1116] font-semibold text-sm hover:bg-cyan-400 disabled:opacity-40 transition-colors flex items-center gap-2"
        >
          <Send className="w-4 h-4" />
          Query
        </button>
      </form>
    </div>
  );
};
