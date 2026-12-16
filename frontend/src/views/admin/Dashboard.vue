<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { listProjects } from '@/api/admin'
import {
  getAdminStats,
  getMyStats,
  type DashboardStats,
  type ProjectStats,
  type RecentTicket,
} from '@/api/stats'
import type { ProjectBrief } from '@/api/client'
import { useSession } from '@/stores/session'
import { SEVERITY_TAG, SEVERITY_ZH, type Severity } from '@/utils/cvss'

const router = useRouter()
const session = useSession()

const days = ref(0)
const projectId = ref<string | null>(null)
const projects = ref<ProjectBrief[]>([])
const stats = ref<DashboardStats | null>(null)
const loading = ref(false)
const loadedOnce = ref(false)

const isAdmin = computed(() => session.principal === 'admin')

const SEV_COLORS: Record<Severity, string> = {
  low: 'var(--vf-sev-low)',
  medium: 'var(--vf-sev-medium)',
  high: 'var(--vf-sev-high)',
  critical: 'var(--vf-sev-critical)',
}
const SEV_ORDER = ['critical', 'high', 'medium', 'low'] as const

async function reload() {
  loading.value = true
  try {
    const params = { project_id: projectId.value ?? undefined, days: days.value }
    stats.value = await (isAdmin.value ? getAdminStats(params) : getMyStats(params))
    loadedOnce.value = true
  } catch (e) {
    ElMessage.error((e as Error).message || '看板数据加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  if (isAdmin.value) {
    try {
      projects.value = await listProjects()
    } catch {
      /* 项目列表失败不阻塞看板（选择器为空即可） */
    }
  } else {
    // 测试人员：项目选择器来自本人授权项目（会话已加载）
    projects.value = session.projects.map((p) => ({ ...p }))
  }
  await reload()
})

const o = computed(() => stats.value?.overview)

const rangeLabel = computed(() =>
  days.value === 0 ? '全部时间' : days.value === 1 ? '今天' : `最近 ${days.value} 天`,
)
const scopeLabel = computed(() =>
  projectId.value
    ? (projects.value.find((p) => p.id === projectId.value)?.name ?? '指定项目')
    : isAdmin.value
      ? '全部项目'
      : '全部授权项目',
)

const criticalHighPct = computed(() => {
  const total = stats.value?.severity.total ?? 0
  if (!total) return null
  return Math.round(((o.value?.critical_high_count ?? 0) / total) * 100)
})

/** 严重度分布行（横向条形，颜色=状态阶梯，数值在条尾） */
const sevRows = computed(() => {
  const s = stats.value?.severity
  if (!s || s.total === 0) return []
  const max = Math.max(s.low, s.medium, s.high, s.critical, 1)
  return SEV_ORDER.slice()
    .reverse()
    .map((sev) => ({
      sev,
      label: SEVERITY_ZH[sev],
      color: SEV_COLORS[sev],
      count: s[sev],
      pct: Math.round((s[sev] / max) * 100),
    }))
})

function focusProject(row: ProjectStats) {
  projectId.value = row.id
  reload()
}

function openTicket(row: RecentTicket) {
  router.push(`/admin/tickets/${row.id}`)
}

/** 项目行严重度分割条片段（2px 表面留白由 gap 实现） */
function segs(row: { low: number; medium: number; high: number; critical: number }) {
  const total = row.low + row.medium + row.high + row.critical
  if (!total) return []
  return SEV_ORDER.map((sev) => ({
    sev,
    count: row[sev],
    pct: (row[sev] / total) * 100,
    color: SEV_COLORS[sev],
  })).filter((s) => s.count > 0)
}

function fmtTime(v: string | null): string {
  if (!v) return '—'
  return new Date(v).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

/* ---------------- 近 14 天趋势（SVG 柱图，单色系） ---------------- */

const W = 640
const H = 210
const ML = 34
const MR = 10
const MT = 18
const MB = 26

const trendChart = computed(() => {
  const data = stats.value?.trend ?? []
  const plotW = W - ML - MR
  const plotH = H - MT - MB
  const slot = plotW / Math.max(data.length, 1)
  const colW = Math.min(24, slot * 0.6)
  const maxCount = Math.max(...data.map((d) => d.count), 0)
  const yMax = Math.max(2, Math.ceil(maxCount / 2) * 2)
  const baseY = MT + plotH
  const cols = data.map((d, i) => {
    const h = (d.count / yMax) * plotH
    const x = ML + i * slot + (slot - colW) / 2
    const y = baseY - h
    const r = Math.min(4, colW / 2, h)
    // 顶部 4px 圆角、基线直角
    const path =
      h <= 0
        ? ''
        : `M ${x} ${baseY} L ${x} ${y + r} Q ${x} ${y} ${x + r} ${y} L ${x + colW - r} ${y} Q ${x + colW} ${y} ${x + colW} ${y + r} L ${x + colW} ${baseY} Z`
    return { ...d, i, x, y, h, colW, path, slot, slotX: ML + i * slot }
  })
  const ticks = [0, yMax / 2, yMax]
  return { cols, yMax, baseY, slot, ticks, plotH, maxCount }
})

const hoveredIdx = ref<number | null>(null)
const tip = ref({ show: false, x: 0, y: 0, idx: -1 })
const chartCard = ref<HTMLElement | null>(null)

function showTip(idx: number, ev: MouseEvent | FocusEvent) {
  const card = chartCard.value
  if (!card) return
  const rect = card.getBoundingClientRect()
  let x: number
  let y: number
  if ('clientX' in ev && ev.type === 'mousemove') {
    x = ev.clientX - rect.left + 14
    y = ev.clientY - rect.top - 12
  } else {
    // 键盘聚焦：定位到柱顶
    const col = trendChart.value.cols[idx]
    x = col.slotX + col.slot / 2
    y = col.y - 8
  }
  if (x > rect.width - 170) x -= 190
  tip.value = { show: true, x, y, idx }
  hoveredIdx.value = idx
}

function hideTip() {
  tip.value = { show: false, x: 0, y: 0, idx: -1 }
  hoveredIdx.value = null
}

const tipPoint = computed(() =>
  tip.value.idx >= 0 ? (stats.value?.trend[tip.value.idx] ?? null) : null,
)

/* ---------------- Top 目标 ---------------- */

const topTargetsView = computed(() => {
  const list = stats.value?.top_targets ?? []
  const max = Math.max(...list.map((t) => t.count), 1)
  return list.map((t) => ({ ...t, pct: Math.round((t.count / max) * 100) }))
})
</script>

<template>
  <div class="page dash">
    <div class="toolbar">
      <h2>汇总看板</h2>
    </div>

    <!-- 筛选单行：日期范围在前，项目在后；作用于下方全部内容 -->
    <div class="filters">
      <el-radio-group v-model="days" @change="reload">
        <el-radio-button :value="1">今天</el-radio-button>
        <el-radio-button :value="3">最近3天</el-radio-button>
        <el-radio-button :value="7">最近一周</el-radio-button>
        <el-radio-button :value="0">全部时间</el-radio-button>
      </el-radio-group>
      <el-select
        v-model="projectId"
        clearable
        filterable
        placeholder="全部项目"
        style="width: 240px"
        @change="reload"
      >
        <el-option v-for="p in projects" :key="p.id" :value="p.id" :label="p.name" />
      </el-select>
      <span class="scope-note">当前范围：{{ scopeLabel }} · {{ rangeLabel }}</span>
    </div>

    <div class="dash-body" :class="{ dim: loading && loadedOnce }">
      <template v-if="stats && o">
        <!-- KPI 磁贴行 -->
        <div class="tiles" :style="{ gridTemplateColumns: `repeat(${isAdmin ? 6 : 5}, 1fr)` }">
          <div class="tile">
            <span class="tile-label">工单总数</span>
            <span class="tile-value">{{ o.tickets_in_range }}</span>
            <span class="tile-sub">{{ isAdmin ? `全部时间 ${o.tickets_total}` : '我提交的工单' }}</span>
          </div>
          <div class="tile">
            <span class="tile-label">今日新增</span>
            <span class="tile-value">{{ o.today_count }}</span>
            <span class="tile-sub">{{ scopeLabel }}</span>
          </div>
          <div class="tile">
            <span class="tile-label">项目总数</span>
            <span class="tile-value">
              {{ o.projects_active }}<span class="tile-unit">/ {{ o.projects_total }}</span>
            </span>
            <span class="tile-sub">{{ isAdmin ? '进行中 / 未删除' : '我的授权项目' }}</span>
          </div>
          <div class="tile" v-if="isAdmin">
            <span class="tile-label">有效 key</span>
            <span class="tile-value">{{ o.active_keys }}</span>
            <span class="tile-sub">范围内 {{ o.testers_total }} 人提交过</span>
          </div>
          <div class="tile">
            <span class="tile-label">平均 CVSS</span>
            <span class="tile-value">{{ o.avg_score !== null ? o.avg_score.toFixed(1) : '—' }}</span>
            <span class="tile-sub">最高 {{ o.max_score !== null ? o.max_score.toFixed(1) : '—' }}</span>
          </div>
          <div class="tile tile-alert">
            <span class="tile-label">严重 + 高危</span>
            <span class="tile-value">{{ o.critical_high_count }}</span>
            <span class="tile-sub">占范围内 {{ criticalHighPct !== null ? criticalHighPct + '%' : '—' }}</span>
          </div>
        </div>

        <!-- 图表行 -->
        <div class="charts">
          <div class="card">
            <h3>严重度分布</h3>
            <p class="card-sub">{{ rangeLabel }} · {{ scopeLabel }}</p>
            <div v-if="sevRows.length" class="sev-rows">
              <div
                v-for="row in sevRows"
                :key="row.sev"
                class="sev-row"
                tabindex="0"
                :title="`${row.label}：${row.count} 条，占 ${Math.round((row.count / stats!.severity.total) * 100)}%`"
              >
                <span class="sev-name">
                  <i class="dot" :style="{ background: row.color }" />{{ row.label }}
                </span>
                <div class="sev-track">
                  <div class="sev-bar" :class="{ hovered: false }" :style="{ width: row.pct + '%', background: row.color }" />
                </div>
                <span class="sev-count">{{ row.count }}</span>
              </div>
            </div>
            <p v-else class="empty-hint">范围内暂无工单</p>
          </div>

          <div class="card" ref="chartCard">
            <h3>近 14 天新增趋势</h3>
            <p class="card-sub">按提交日 · {{ scopeLabel }} · 固定 14 天窗口</p>
            <div class="trend-wrap">
              <svg :viewBox="`0 0 ${W} ${H}`" class="trend-svg" role="img" aria-label="近14天每日新增工单柱状图">
                <!-- 网格线与刻度（细实线、退后） -->
                <g v-for="t in trendChart.ticks" :key="t">
                  <line
                    :x1="ML" :x2="W - MR"
                    :y1="trendChart.baseY - (t / trendChart.yMax) * trendChart.plotH"
                    :y2="trendChart.baseY - (t / trendChart.yMax) * trendChart.plotH"
                    class="grid"
                  />
                  <text
                    :x="ML - 6"
                    :y="trendChart.baseY - (t / trendChart.yMax) * trendChart.plotH + 4"
                    class="tick-label"
                    text-anchor="end"
                  >{{ t }}</text>
                </g>
                <!-- 柱 -->
                <path
                  v-for="c in trendChart.cols"
                  :key="c.i"
                  :d="c.path"
                  :fill="hoveredIdx === c.i ? 'var(--el-color-primary-dark-2)' : 'var(--el-color-primary)'"
                  class="col"
                />
                <!-- 选择性直接标注：峰值与最新一天 -->
                <text
                  v-for="c in trendChart.cols.filter(
                    (x) => x.count > 0 && (x.count === trendChart.maxCount || x.i === trendChart.cols.length - 1),
                  )"
                  :key="'lbl' + c.i"
                  :x="c.x + c.colW / 2"
                  :y="c.y - 5"
                  class="cap-label"
                  text-anchor="middle"
                >{{ c.count }}</text>
                <!-- X 轴日期 -->
                <text
                  v-for="c in trendChart.cols"
                  :key="'x' + c.i"
                  :x="c.x + c.colW / 2"
                  :y="H - 8"
                  class="tick-label"
                  text-anchor="middle"
                >{{ c.date }}</text>
                <!-- 命中区（大于柱本体） -->
                <rect
                  v-for="c in trendChart.cols"
                  :key="'hit' + c.i"
                  :x="c.slotX" :y="MT" :width="c.slot" :height="trendChart.plotH"
                  class="hit"
                  tabindex="0"
                  :aria-label="`${c.date} 新增 ${c.count} 条`"
                  @mousemove="showTip(c.i, $event)"
                  @focus="showTip(c.i, $event)"
                  @mouseleave="hideTip"
                  @blur="hideTip"
                />
              </svg>
              <div
                v-if="tip.show && tipPoint"
                class="svg-tip"
                :style="{ left: tip.x + 'px', top: tip.y + 'px' }"
              >
                <div class="tip-val">{{ tipPoint.count }} 条</div>
                <div class="tip-date">{{ tipPoint.date }}</div>
                <div
                  v-for="s in SEV_ORDER"
                  :key="s"
                  v-show="tipPoint[s] > 0"
                  class="tip-row"
                >
                  <i class="line-key" :style="{ background: SEV_COLORS[s] }" />
                  {{ SEVERITY_ZH[s] }} {{ tipPoint[s] }}
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 项目维度（含分割条 + 表格视图） -->
        <div class="card">
          <h3>项目维度</h3>
          <p class="card-sub">全部时间累计 · 点击行聚焦该项目</p>
          <el-table
            :data="stats.projects"
            border
            size="small"
            :row-class-name="() => 'proj-row'"
            @row-click="focusProject"
          >
            <el-table-column prop="name" label="项目" min-width="150" show-overflow-tooltip>
              <template #default="{ row }">
                {{ row.name }}
                <el-tag v-if="row.status !== 'active'" size="small" type="info" effect="plain">已归档</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="ticket_count" label="工单数" width="80" />
            <el-table-column label="严重度分布" min-width="170">
              <template #default="{ row }">
                <div class="seg"><span v-for="s in segs(row)" :key="s.sev" class="seg-i" :style="{ flexBasis: s.pct + '%', background: s.color }" /></div>
              </template>
            </el-table-column>
            <el-table-column v-for="sev in SEV_ORDER.slice().reverse()" :key="sev" :prop="sev" width="64" align="center">
              <template #header>
                <span class="h-dot"><i class="dot" :style="{ background: SEV_COLORS[sev] }" />{{ SEVERITY_ZH[sev] }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="today_count" label="今日" width="64" align="center" />
            <el-table-column label="最近提交" width="110">
              <template #default="{ row }">{{ fmtTime(row.last_ticket_at) }}</template>
            </el-table-column>
            <template #empty>还没有项目</template>
          </el-table>
        </div>

        <!-- Top 目标 + 最近工单 -->
        <div class="charts">
          <div class="card">
            <h3>Top 被测目标</h3>
            <p class="card-sub">{{ rangeLabel }} · {{ scopeLabel }} · 按工单数排序</p>
            <div v-if="topTargetsView.length" class="target-rows">
              <div
                v-for="(t, i) in topTargetsView"
                :key="t.target"
                class="target-row"
                :title="`${t.target}：${t.count} 条，最高 CVSS ${t.max_score.toFixed(1)}`"
              >
                <span class="target-rank">{{ i + 1 }}</span>
                <span class="target-name">{{ t.target }}</span>
                <div class="target-track">
                  <div class="target-bar" :style="{ width: t.pct + '%' }" />
                </div>
                <span class="target-count">{{ t.count }}</span>
              </div>
            </div>
            <p v-else class="empty-hint">范围内暂无工单</p>
          </div>

          <div class="card">
            <h3>最近工单</h3>
            <p class="card-sub">{{ rangeLabel }} · {{ scopeLabel }} · 最新 10 条，点击查看详情</p>
            <el-table
              :data="stats.recent_tickets"
              size="small"
              :row-class-name="() => 'proj-row'"
              @row-click="openTicket"
            >
              <el-table-column label="编号" width="76">
                <template #default="{ row }"><span class="mono">{{ row.seq_label }}</span></template>
              </el-table-column>
              <el-table-column prop="title" label="漏洞标题" min-width="160" show-overflow-tooltip />
              <el-table-column label="等级" width="70">
                <template #default="{ row }">
                  <el-tag :type="SEVERITY_TAG[row.severity as Severity]" size="small">
                    {{ SEVERITY_ZH[row.severity as Severity] }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column label="CVSS" width="66">
                <template #default="{ row }">{{ row.cvss_score.toFixed(1) }}</template>
              </el-table-column>
              <el-table-column v-if="!projectId" prop="project_name" label="项目" width="120" show-overflow-tooltip />
              <el-table-column v-if="isAdmin" prop="submitter" label="提交人" width="90" show-overflow-tooltip />
              <el-table-column label="时间" width="110">
                <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
              </el-table-column>
              <template #empty>范围内暂无工单</template>
            </el-table>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.dash {
  max-width: 1240px;
}
.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.filters {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 14px 0 16px;
}
.scope-note {
  color: var(--vf-text-2);
  font-size: 13px;
}
.dash-body {
  transition: opacity 0.15s;
}
.dash-body.dim {
  opacity: 0.55;
  pointer-events: none;
}

/* ---- KPI 磁贴 ---- */
.tiles {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 12px;
  margin-bottom: 16px;
}
.tile {
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 12px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 3px;
}
.tile-label {
  font-size: 12px;
  color: var(--vf-text-2);
}
.tile-value {
  font-size: 28px;
  font-weight: 600;
  color: var(--vf-ink);
  line-height: 1.15;
}
.tile-unit {
  font-size: 15px;
  font-weight: 500;
  color: var(--vf-text-2);
}
.tile-sub {
  font-size: 12px;
  color: var(--vf-text-2);
}
.tile-alert .tile-value {
  color: var(--vf-sev-critical);
}

/* ---- 卡片 ---- */
.charts {
  display: grid;
  grid-template-columns: 1fr 1.4fr;
  gap: 12px;
  margin-bottom: 16px;
}
.card {
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 12px;
  padding: 16px 18px;
  margin-bottom: 16px;
  position: relative;
}
.charts .card {
  margin-bottom: 0;
}
.card h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--vf-ink);
}
.card-sub {
  margin: 3px 0 12px;
  font-size: 12px;
  color: var(--vf-text-2);
}
.empty-hint {
  color: var(--vf-text-2);
  font-size: 13px;
  text-align: center;
  padding: 24px 0;
}

/* ---- 严重度分布条形 ---- */
.sev-rows {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sev-row {
  display: grid;
  grid-template-columns: 64px 1fr 40px;
  align-items: center;
  gap: 10px;
}
.sev-row:focus-visible {
  outline: 2px solid var(--el-color-primary-light-5);
  border-radius: 6px;
}
.sev-name {
  font-size: 13px;
  color: var(--vf-text);
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  display: inline-block;
}
.sev-track {
  background: var(--el-fill-color-light);
  border-radius: 0 4px 4px 0;
  height: 16px;
  overflow: hidden;
}
.sev-bar {
  height: 100%;
  border-radius: 0 4px 4px 0;
  min-width: 0;
  transition: width 0.25s ease;
}
.sev-row:hover .sev-bar {
  filter: brightness(1.08);
}
.sev-count {
  font-size: 14px;
  font-weight: 600;
  color: var(--vf-ink);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

/* ---- 趋势柱图 ---- */
.trend-wrap {
  position: relative;
}
.trend-svg {
  width: 100%;
  height: auto;
  display: block;
}
.grid {
  stroke: var(--vf-line-soft);
  stroke-width: 1;
}
.tick-label {
  font-size: 11px;
  fill: var(--vf-text-2);
  font-family: inherit;
}
.cap-label {
  font-size: 11px;
  font-weight: 600;
  fill: var(--vf-text);
}
.col {
  transition: fill 0.1s;
}
.hit {
  fill: transparent;
  cursor: pointer;
  outline: none;
}
.hit:focus-visible {
  fill: rgba(79, 70, 229, 0.08);
}
.svg-tip {
  position: absolute;
  z-index: 10;
  background: #fff;
  border: 1px solid var(--vf-line-soft);
  border-radius: 8px;
  box-shadow: var(--vf-shadow-lg);
  padding: 8px 12px;
  pointer-events: none;
  min-width: 96px;
}
.tip-val {
  font-size: 15px;
  font-weight: 600;
  color: var(--vf-ink);
}
.tip-date {
  font-size: 12px;
  color: var(--vf-text-2);
  margin-bottom: 4px;
}
.tip-row {
  font-size: 12px;
  color: var(--vf-text);
  display: flex;
  align-items: center;
  gap: 6px;
  line-height: 1.7;
}
.line-key {
  width: 10px;
  height: 2px;
  border-radius: 1px;
  display: inline-block;
}

/* ---- 项目维度表 ---- */
.proj-row {
  cursor: pointer;
}
.seg {
  display: flex;
  gap: 2px;
  height: 8px;
  border-radius: 4px;
  overflow: hidden;
  background: var(--el-fill-color-light);
}
.seg-i {
  height: 100%;
}
.seg-i:first-child {
  border-radius: 4px 0 0 4px;
}
.seg-i:last-child {
  border-radius: 0 4px 4px 0;
}
.seg-i:only-child {
  border-radius: 4px;
}
.h-dot {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-weight: 600;
}

/* ---- Top 目标 ---- */
.target-rows {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.target-row {
  display: grid;
  grid-template-columns: 22px minmax(90px, 34%) 1fr 34px;
  align-items: center;
  gap: 10px;
}
.target-rank {
  font-size: 12px;
  color: var(--vf-text-2);
  text-align: center;
}
.target-name {
  font-size: 13px;
  color: var(--vf-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.target-track {
  background: var(--el-fill-color-light);
  height: 16px;
  border-radius: 0 4px 4px 0;
  overflow: hidden;
}
.target-bar {
  height: 100%;
  background: var(--el-color-primary);
  border-radius: 0 4px 4px 0;
  opacity: 0.85;
  transition: width 0.25s ease;
}
.target-row:hover .target-bar {
  opacity: 1;
}
.target-count {
  font-size: 14px;
  font-weight: 600;
  color: var(--vf-ink);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1100px) {
  .tiles {
    grid-template-columns: repeat(3, 1fr);
  }
  .charts {
    grid-template-columns: 1fr;
  }
}
</style>
