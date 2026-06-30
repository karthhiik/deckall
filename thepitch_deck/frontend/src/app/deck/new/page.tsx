"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";

type InputMode = "prompt" | "upload" | "structured";

export default function NewDeck() {
  const [mode, setMode] = useState<InputMode>("prompt");
  const [prompt, setPrompt] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-6 relative">
      {/* Background */}
      <div className="absolute inset-0 gradient-mesh opacity-20" aria-hidden="true" />

      <div className="relative z-10 w-full max-w-2xl mx-auto">
        {/* Header */}
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          className="text-center mb-12"
        >
          <h1 className="text-heading-1 text-text-primary">
            What are you building?
          </h1>
          <p className="mt-3 text-body text-text-secondary">
            Describe your company in a few sentences. We handle the research, structure, and design.
          </p>
        </motion.div>

        {/* Input mode tabs */}
        <motion.div
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          className="flex items-center justify-center gap-1 mb-8 p-1 rounded-lg bg-surface-raised border border-border-subtle w-fit mx-auto"
        >
          {[
            { id: "prompt" as const, label: "Describe it" },
            { id: "upload" as const, label: "Upload deck" },
            { id: "structured" as const, label: "Fill details" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setMode(tab.id)}
              className={`px-4 py-1.5 rounded-md text-body-sm font-medium transition-all duration-200 ${
                mode === tab.id
                  ? "bg-surface-overlay text-text-primary shadow-elevation-1"
                  : "text-text-muted hover:text-text-secondary"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </motion.div>

        {/* Input area */}
        <AnimatePresence mode="wait">
          {mode === "prompt" && (
            <motion.div
              key="prompt"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
            >
              <div className="relative group">
                <textarea
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="e.g. AI-powered payments platform that saves merchants $170K/year by cutting interchange fees from 2.9% to 1.2%. We have 3 of Stripe's top 100 merchants. Raising $12M Series A."
                  rows={5}
                  className="w-full px-5 py-4 rounded-xl bg-surface border border-border-subtle text-text-primary text-body placeholder:text-text-muted resize-none focus:outline-none focus:border-accent/40 focus:ring-1 focus:ring-accent/20 transition-all duration-200"
                />
                {/* Character count */}
                <span className="absolute bottom-3 right-4 text-caption text-text-muted">
                  {prompt.length}/2000
                </span>
              </div>

              {/* Options row */}
              <div className="mt-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <select className="px-3 py-1.5 rounded-md bg-surface-raised border border-border-subtle text-text-secondary text-body-sm focus:outline-none focus:border-accent/40">
                    <option value="10">10 slides</option>
                    <option value="8">8 slides</option>
                    <option value="12">12 slides</option>
                    <option value="15">15 slides</option>
                  </select>
                  <select className="px-3 py-1.5 rounded-md bg-surface-raised border border-border-subtle text-text-secondary text-body-sm focus:outline-none focus:border-accent/40">
                    <option value="standard">Standard</option>
                    <option value="premium">Premium</option>
                  </select>
                </div>

                <button
                  onClick={() => setIsGenerating(true)}
                  disabled={prompt.length < 20 || isGenerating}
                  className="px-6 py-2.5 rounded-md bg-text-primary text-text-inverse font-medium text-body disabled:opacity-30 disabled:cursor-not-allowed hover:bg-white transition-colors duration-200 shine-hover"
                >
                  {isGenerating ? "Generating..." : "Generate deck"}
                </button>
              </div>
            </motion.div>
          )}

          {mode === "upload" && (
            <motion.div
              key="upload"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
            >
              <div className="border-2 border-dashed border-border rounded-xl p-12 text-center hover:border-accent/30 transition-colors duration-300 cursor-pointer group">
                <div className="w-12 h-12 rounded-lg bg-surface-raised border border-border-subtle flex items-center justify-center mx-auto mb-4 group-hover:border-accent/30 transition-colors">
                  <svg className="w-5 h-5 text-text-muted group-hover:text-accent transition-colors" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                  </svg>
                </div>
                <p className="text-body text-text-secondary">
                  Drop your existing deck here
                </p>
                <p className="mt-1 text-body-sm text-text-muted">
                  PPTX or PDF — we&apos;ll extract, analyze, and rebuild it better
                </p>
              </div>
            </motion.div>
          )}

          {mode === "structured" && (
            <motion.div
              key="structured"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
              className="space-y-4"
            >
              {[
                { label: "Company name", placeholder: "NovaPay" },
                { label: "One-liner", placeholder: "Cut merchant interchange fees from 2.9% to 1.2%" },
                { label: "Industry", placeholder: "Fintech / Payments" },
                { label: "Stage", placeholder: "Series A" },
                { label: "Raising", placeholder: "$12M" },
              ].map((field) => (
                <div key={field.label}>
                  <label className="block text-body-sm text-text-secondary mb-1.5">
                    {field.label}
                  </label>
                  <input
                    type="text"
                    placeholder={field.placeholder}
                    className="w-full px-4 py-2.5 rounded-md bg-surface border border-border-subtle text-text-primary text-body placeholder:text-text-muted focus:outline-none focus:border-accent/40 focus:ring-1 focus:ring-accent/20 transition-all duration-200"
                  />
                </div>
              ))}
              <button className="w-full mt-4 px-6 py-2.5 rounded-md bg-text-primary text-text-inverse font-medium text-body hover:bg-white transition-colors duration-200 shine-hover">
                Generate deck
              </button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </main>
  );
}
