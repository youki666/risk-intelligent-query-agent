/**
 * 智能体执行流程图组件
 * 严格按先后顺序展示各步骤状态，SVG 连线连接
 */
import { Check, ChevronRight, LoaderCircle, Minus, X } from "lucide-react";
import { cn } from "../lib/format";
import type { ProgressStatus, StepState } from "../types/agent";

type FlowStatus = ProgressStatus;

/* 步骤定义：严格按执行顺序排列，parallel 分组用于并排展示 */
const pipeline: (string | string[])[] = [
  "抽取关键词",
  "场景鉴权",
  ["召回字段信息", "召回字段取值", "召回指标信息", "召回风控实体"],
  "合并召回信息",
  "权限过滤",
  ["过滤表信息", "过滤指标信息"],
  "添加额外上下文",
  "生成SQL",
  "校验SQL",
  "校正SQL",
  "执行SQL",
];

const NODE_GAP = 28;

function getStatusMap(steps: StepState[]) {
  return steps.reduce<Record<string, StepState>>((map, item) => {
    map[item.step] = item;
    return map;
  }, {});
}

function statusFor(step: string, map: Record<string, StepState>): FlowStatus {
  return map[step]?.status ?? "pending";
}

function NodeIcon({ status }: { status: FlowStatus }) {
  if (status === "running") return <LoaderCircle className="h-3.5 w-3.5 animate-spin" />;
  if (status === "success") return <Check className="h-3.5 w-3.5" />;
  if (status === "error") return <X className="h-3.5 w-3.5" />;
  return <Minus className="h-3.5 w-3.5" />;
}

function statusColor(status: FlowStatus) {
  if (status === "running") return { border: "#c9a039", bg: "#f9f2e0", text: "#3d3a2e", dot: "#c9a039" };
  if (status === "success") return { border: "#7a9e6b", bg: "#e8f2e3", text: "#3d3a2e", dot: "#7a9e6b" };
  if (status === "error") return { border: "#c7543e", bg: "#fbeae6", text: "#c7543e", dot: "#c7543e" };
  return { border: "#d4cfc8", bg: "#f8f6f1", text: "#b0a99e", dot: "#d4cfc8" };
}

export function StepRail({ steps = [] }: { steps?: StepState[] }) {
  if (steps.length === 0) return null;

  const statusMap = getStatusMap(steps);
  const isBranch = (step: string) => step === "校正SQL";

  /* 展开 pipeline 成 (step, isParallelGroup) 行 */
  const rows: { steps: string[]; single: boolean }[] = [];
  for (const item of pipeline) {
    if (Array.isArray(item)) {
      rows.push({ steps: item, single: false });
    } else {
      rows.push({ steps: [item], single: true });
    }
  }

  return (
    <section className="mt-4 border border-ink/10 bg-white/40 px-4 py-4 shadow-line">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div className="text-sm font-semibold text-ink">执行流程</div>
        <div className="text-xs text-ink/45">LangGraph</div>
      </div>

      <div className="flex flex-col items-center py-2">
        {rows.map((row, rowIdx) => {
          const isLast = rowIdx === rows.length - 1;

          return (
            <div key={rowIdx} className="flex flex-col items-center">
              {/* Row of nodes */}
              <div className="flex items-center gap-3">
                {row.single ? (
                  <StepNode
                    step={row.steps[0]}
                    status={statusFor(row.steps[0], statusMap)}
                    branch={isBranch(row.steps[0])}
                  />
                ) : (
                  <>
                    {row.steps.map((step, si) => (
                      <div key={step} className="flex items-center gap-3">
                        <StepNode step={step} status={statusFor(step, statusMap)} />
                        {si < row.steps.length - 1 && (
                          <ChevronRight className="h-4 w-4 text-ink/15 shrink-0" />
                        )}
                      </div>
                    ))}
                  </>
                )}
              </div>

              {/* Connector to next row */}
              {!isLast && (
                <svg width={20} height={NODE_GAP + 8} className="shrink-0">
                  <line
                    x1={10} y1={0} x2={10} y2={NODE_GAP + 2}
                    stroke="#d4cfc8"
                    strokeWidth={1.5}
                  />
                  <polygon points="6,22 10,30 14,22" fill="#d4cfc8" />
                </svg>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function StepNode({ step, status, branch }: { step: string; status: FlowStatus; branch?: boolean }) {
  const c = statusColor(status);
  return (
    <div
      className={cn(
        "flex items-center gap-2 border px-3 py-2 text-sm font-semibold transition shrink-0",
        branch && "border-dashed",
      )}
      style={{
        borderColor: c.border,
        backgroundColor: c.bg,
        color: c.text,
      }}
    >
      <span
        className="grid h-6 w-6 shrink-0 place-items-center rounded-full"
        style={{ backgroundColor: status === "pending" ? "rgba(32,32,29,0.05)" : `${c.dot}22`, color: c.dot }}
      >
        <NodeIcon status={status} />
      </span>
      <span className="whitespace-nowrap text-xs">{step}</span>
      {branch && <span className="ml-auto text-[10px] opacity-50">条件</span>}
    </div>
  );
}
