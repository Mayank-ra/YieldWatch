import { Layout } from '@/components/layout';
import { TriggerCard } from '@/components/trigger-card';
import { Activity, AlertCircle, Loader2 } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { Trigger } from '@/lib/mock-data';
import { cn } from '@/lib/utils';

async function fetchTriggers(): Promise<Trigger[]> {
  const response = await fetch('/api/triggers');
  if (!response.ok) {
    throw new Error('Failed to fetch triggers');
  }
  return response.json();
}

function TriggerCardSkeleton() {
  return (
    <div className="bg-card border border-border p-6 relative overflow-hidden animate-pulse">
      <div className="flex justify-between items-start mb-4">
        <div className="h-6 w-24 bg-muted rounded" />
        <div className="h-6 w-16 bg-muted rounded" />
      </div>
      
      <div className="space-y-2 mb-4">
        <div className="h-5 w-3/4 bg-muted rounded" />
        <div className="h-4 w-full bg-muted rounded" />
        <div className="h-4 w-5/6 bg-muted rounded" />
      </div>
      
      <div className="space-y-2 mt-6">
        <div className="h-12 w-full bg-muted rounded" />
        <div className="h-12 w-full bg-muted rounded" />
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { data: triggers = [], isLoading, error, isFetching } = useQuery({
    queryKey: ['triggers'],
    queryFn: fetchTriggers,
    refetchInterval: 3000,
  });

  const activeTriggers = triggers.filter(t => t.status === 'PENDING' || t.status === 'VOTING');

  return (
    <Layout>
      <div className="flex items-end justify-between mb-8 border-b border-border pb-4">
        <div>
          <h2 className="text-3xl font-bold text-white tracking-wider mb-1">LIVE FEED</h2>
          <p className="text-muted-foreground font-mono text-sm">
            {!isLoading && (
              <>
                Monitoring <span className="text-primary">{activeTriggers.length}</span> active trigger{activeTriggers.length !== 1 ? 's' : ''}
              </>
            )}
            {isLoading && <span className="animate-pulse">Initializing scanner...</span>}
          </p>
        </div>
        <div className={cn(
          "flex items-center gap-2 transition-all",
          isFetching && !isLoading ? "text-primary animate-pulse" : "text-primary/50"
        )}>
          {isFetching && !isLoading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Activity className="w-4 h-4" />
          )}
          <span className="text-xs font-mono font-bold uppercase">
            {isFetching && !isLoading ? "Syncing..." : "Real-time"}
          </span>
        </div>
      </div>

      {isLoading && (
        <div className="space-y-6">
          <div className="text-center text-primary font-mono py-6 flex items-center justify-center gap-3">
            <Loader2 className="w-5 h-5 animate-spin" />
            <span className="text-sm">Scanning DeFi protocols for opportunities...</span>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-6">
            <TriggerCardSkeleton />
            <TriggerCardSkeleton />
            <TriggerCardSkeleton />
          </div>
        </div>
      )}

      {error && (
        <div className="text-center font-mono py-12 border border-destructive/50 bg-destructive/10 p-6 rounded">
          <AlertCircle className="w-12 h-12 text-destructive mx-auto mb-4" />
          <p className="text-destructive text-lg mb-2">Connection Error</p>
          <p className="text-muted-foreground text-sm">Failed to fetch triggers. Please check your API connection.</p>
        </div>
      )}

      {!isLoading && !error && activeTriggers.length === 0 && (
        <div className="text-center font-mono py-16 border border-border/50 bg-card/50 p-8 rounded">
          <Activity className="w-16 h-16 text-muted-foreground/30 mx-auto mb-4" />
          <p className="text-muted-foreground text-lg mb-2">No Active Triggers</p>
          <p className="text-muted-foreground/70 text-sm max-w-md mx-auto">
            All clear! The system is monitoring DeFi protocols. New opportunities will appear here automatically.
          </p>
          <div className="mt-6 flex items-center justify-center gap-2 text-xs text-primary/50">
            <Activity className="w-3 h-3 animate-pulse" />
            <span>Scanning every 60 minutes</span>
          </div>
        </div>
      )}

      {!isLoading && !error && activeTriggers.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-6">
          {activeTriggers.map(trigger => (
            <TriggerCard key={trigger.id} trigger={trigger} />
          ))}
        </div>
      )}
    </Layout>
  );
}
