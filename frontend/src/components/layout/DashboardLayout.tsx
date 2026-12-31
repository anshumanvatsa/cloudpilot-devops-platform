import { Outlet, useLocation } from 'react-router-dom';
import { motion } from 'framer-motion';
import { AppSidebar } from './AppSidebar';
import { TopNav } from './TopNav';
import { useDashboardStore } from '@/store/dashboardStore';
import { useAuthStore } from '@/store/authStore';
import { useIsMobile } from '@/hooks/use-mobile';

export function DashboardLayout() {
  const { sidebarCollapsed } = useDashboardStore();
  const isMobile = useIsMobile();
  const location = useLocation();
  const isGuest = useAuthStore((state) => state.user?.role === 'guest');

  return (
    <div className="min-h-screen bg-background relative overflow-x-hidden">
      <AppSidebar />
      <TopNav />
      <motion.main
        animate={{ marginLeft: isMobile ? 0 : sidebarCollapsed ? 80 : 248 }}
        transition={{ duration: 0.2, ease: 'easeInOut' }}
        className="px-4 py-5 md:px-6 md:py-6"
      >
        {isGuest && (
          <p className="mb-5 rounded-xl border border-primary/30 bg-primary/10 px-4 py-2.5 text-sm text-foreground">
            You're viewing CloudPilot as a guest. Deploying, restarting and rolling back are turned off.
          </p>
        )}
        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.24, ease: 'easeOut' }}
        >
          <Outlet />
        </motion.div>
      </motion.main>
    </div>
  );
}
