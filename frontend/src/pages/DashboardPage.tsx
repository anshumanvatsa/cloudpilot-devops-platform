import { motion } from 'framer-motion';
import { Rocket, Cpu, AlertTriangle, MemoryStick, Activity } from 'lucide-react';
import { useEffect } from 'react';
import { StatCard } from '@/components/ui/stat-card';
import { AreaChartCard } from '@/components/charts/AreaChartCard';
import { useDashboardStore } from '@/store/dashboardStore';
import { Skeleton } from '@/components/ui/skeleton';
import { EmptyState } from '@/components/ui/empty-state';
import { useMetricsSocket } from '@/hooks/useMetricsSocket';

const container = {
  hidden: {},
  show: { transition: { staggerChildren: 0.08 } },
};

export default function DashboardPage() {
  const { metrics, loading, getKpis, loadDashboardData } = useDashboardStore();
  useMetricsSocket();

  useEffect(() => {
    void loadDashboardData();
  }, [loadDashboardData]);

  const kpis = getKpis();
  const percent = (value: number | null) => (value === null ? 'n/a' : `${value}%`);
  const cpuData = metrics.map((point) => ({ time: point.time, cpu: point.cpu }));
  const memoryData = metrics.map((point) => ({ time: point.time, memory: point.memory }));

  return (
    <motion.div variants={container} initial="hidden" animate="show" className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-foreground">Dashboard</h1>
        <p className="text-sm text-muted-foreground mt-1">Your running apps and what they are using right now</p>
      </div>

      {loading.dashboard ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-36 rounded-2xl bg-muted/50" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard title="Active Deployments" value={kpis.activeDeployments} icon={Rocket} delay={0} />
          <StatCard title="CPU Usage" value={percent(kpis.cpu)} change="Average per container" icon={Cpu} delay={1} />
          <StatCard title="Memory Usage" value={percent(kpis.memory)} change="Average per container" icon={MemoryStick} delay={2} />
          <StatCard title="Open Alerts" value={kpis.openAlerts} icon={AlertTriangle} delay={3} />
        </div>
      )}

      {metrics.length === 0 ? (
        <EmptyState
          icon={Activity}
          title="Metrics feed unavailable"
          description="No CloudPilot container is running, or Docker has not reported yet."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <AreaChartCard title="CPU Usage" subtitle="Average per container, from docker stats" data={cpuData} dataKey="cpu" color="hsl(239, 84%, 67%)" gradientId="cpuG" valueFormatter={(v) => `${v}%`} />
          <AreaChartCard title="Memory Usage" subtitle="Average per container, from docker stats" data={memoryData} dataKey="memory" color="hsl(142, 71%, 45%)" gradientId="memG" valueFormatter={(v) => `${v}%`} />
        </div>
      )}
    </motion.div>
  );
}
