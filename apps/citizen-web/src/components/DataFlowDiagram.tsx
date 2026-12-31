"use client";

import React from "react";
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import type { DataFlowEdge, DataFlowNode } from "@aether/shared-types";
import { useI18n } from "@/lib/i18n";

export function DataFlowDiagram({
  nodes,
  edges,
}: {
  nodes: DataFlowNode[];
  edges: DataFlowEdge[];
}) {
  const { t } = useI18n();
  const [viewMode, setViewMode] = React.useState<"graph" | "list">("graph");

  const flowNodes: Node[] = React.useMemo(
    () =>
      nodes.map((n) => ({
        id: n.id,
        position: n.position,
        data: {
          label: (
            <div className="text-left text-xs">
              <div className="font-semibold text-slate-900">{n.data.label}</div>
              {n.data.category ? (
                <div className="mt-0.5 text-[11px] text-slate-600">{n.data.category}</div>
              ) : null}
            </div>
          ),
        },
        style: {
          borderRadius: "10px",
          border:
            n.data.status === "STOPPED"
              ? "1.5px solid #B42318"
              : n.data.processing_basis === "LEGITIMATE_USE"
                ? "1.5px solid #9A4D00"
                : "1.5px solid #1D4ED8",
          background: "#FFFFFF",
          padding: "8px 10px",
          minWidth: 195,
        },
      })),
    [nodes]
  );

  const flowEdges: Edge[] = React.useMemo(
    () =>
      edges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        animated: Boolean(e.animated),
        style: { stroke: e.animated ? "#1D4ED8" : "#64748B", strokeWidth: 2 },
      })),
    [edges]
  );

  return (
    <section aria-labelledby="flow-heading" className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 id="flow-heading" className="text-base font-bold text-slate-900">
          {t.screen2.flowHeading}
        </h2>
        <div role="group" aria-label="Flow view selector" className="inline-flex rounded-lg border border-slate-300 p-0.5">
          <button
            type="button"
            onClick={() => setViewMode("graph")}
            aria-pressed={viewMode === "graph"}
            className={`min-h-[38px] cursor-pointer rounded-md px-3 text-xs font-semibold ${
              viewMode === "graph" ? "bg-[#0F2942] text-white" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            {t.screen2.toggleGraph}
          </button>
          <button
            type="button"
            onClick={() => setViewMode("list")}
            aria-pressed={viewMode === "list"}
            className={`min-h-[38px] cursor-pointer rounded-md px-3 text-xs font-semibold ${
              viewMode === "list" ? "bg-[#0F2942] text-white" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            {t.screen2.toggleList}
          </button>
        </div>
      </div>

      {viewMode === "graph" ? (
        <div className="h-[340px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
          <ReactFlow nodes={flowNodes} edges={flowEdges} fitView proOptions={{ hideAttribution: true }}>
            <Background color="#cbd5e1" gap={18} />
            <Controls />
          </ReactFlow>
        </div>
      ) : (
        <ul className="space-y-2 text-sm">
          {edges.map((e) => {
            const targetNode = nodes.find((n) => n.id === e.target);
            const sourceNode = nodes.find((n) => n.id === e.source);
            return (
              <li
                key={e.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2"
              >
                <span className="font-medium text-slate-900">
                  {sourceNode?.data.label || e.source} → {targetNode?.data.label || e.target}
                </span>
                <span className="rounded bg-white px-2 py-0.5 text-xs font-semibold text-slate-700">
                  {e.label}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
