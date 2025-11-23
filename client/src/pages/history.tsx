import { Layout } from '@/components/layout';
import { cn } from '@/lib/utils';
import { format } from 'date-fns';
import { CheckCircle, XCircle, Clock } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { Trigger } from '@/lib/mock-data';

async function fetchTriggers(): Promise<Trigger[]> {
  const response = await fetch('/api/triggers');
  if (!response.ok) {
    throw new Error('Failed to fetch triggers');
  }
  return response.json();
}

export default function HistoryPage() {
  const { data: triggers = [], isLoading } = useQuery({
    queryKey: ['triggers'],
    queryFn: fetchTriggers,
    refetchInterval: 3000,
  });

  const allTriggers = [...triggers].sort((a, b) => 
    new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
  );

  return (
    <Layout>
       <div className="flex items-end justify-between mb-8 border-b border-border pb-4">
        <div>
          <h2 className="text-3xl font-bold text-white tracking-wider mb-1">EXECUTION LOGS</h2>
          <p className="text-muted-foreground font-mono text-sm">
            Audit trail of all detected events and community decisions
          </p>
        </div>
      </div>

      {isLoading ? (
        <div className="text-center text-muted-foreground font-mono py-12">
          <div className="animate-pulse">Loading history...</div>
        </div>
      ) : (
        <div className="bg-card border border-border overflow-hidden relative">
          <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary via-accent to-transparent opacity-50" />

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-border bg-muted/20">
                  <th className="p-4 text-xs uppercase tracking-widest font-mono text-muted-foreground">ID</th>
                  <th className="p-4 text-xs uppercase tracking-widest font-mono text-muted-foreground">Type</th>
                  <th className="p-4 text-xs uppercase tracking-widest font-mono text-muted-foreground">Description</th>
                  <th className="p-4 text-xs uppercase tracking-widest font-mono text-muted-foreground">Result</th>
                  <th className="p-4 text-xs uppercase tracking-widest font-mono text-muted-foreground text-right">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/50">
                {allTriggers.map((trigger) => {
                  const winningVote = trigger.votes && trigger.votes.length > 0 
                    ? trigger.votes.reduce((prev, current) => (prev.count > current.count) ? prev : current, trigger.votes[0])
                    : null;
                  const winningAction = winningVote 
                    ? trigger.actions.find(a => a.id === winningVote.choiceId)
                    : null;

                  return (
                    <tr key={trigger.id} className="group hover:bg-white/5 transition-colors font-mono text-sm">
                      <td className="p-4 text-muted-foreground">{trigger.id.split('-')[1]}</td>
                      <td className="p-4">
                        <span className={cn(
                          "px-2 py-1 text-[10px] font-bold uppercase border",
                          trigger.type === 'RISK' ? "text-destructive border-destructive/30 bg-destructive/10" :
                          trigger.type === 'OPPORTUNITY' ? "text-primary border-primary/30 bg-primary/10" :
                          "text-accent border-accent/30 bg-accent/10"
                        )}>
                          {trigger.type}
                        </span>
                      </td>
                      <td className="p-4 max-w-md">
                        <div className="font-bold text-foreground mb-1">{trigger.title}</div>
                        <div className="text-xs text-muted-foreground truncate">{trigger.description}</div>
                      </td>
                      <td className="p-4">
                        <div className="flex items-center gap-2">
                          {trigger.status === 'COMPLETED' || trigger.status === 'EXECUTED' ? (
                            <CheckCircle className="w-5 h-5 text-green-500" />
                          ) : trigger.status === 'EXPIRED' || trigger.status === 'FAILED' ? (
                            <XCircle className="w-5 h-5 text-red-500" />
                          ) : (
                            <Clock className="w-5 h-5 text-blue-500 animate-pulse" />
                          )}
                          <span className={cn(
                            "font-medium",
                            (trigger.status === 'PENDING' || trigger.status === 'VOTING' || trigger.status === 'EXECUTING') ? "text-blue-500" : 
                            (trigger.status === 'COMPLETED' || trigger.status === 'EXECUTED') ? "text-green-500" :
                            (trigger.status === 'EXPIRED' || trigger.status === 'FAILED') ? "text-red-500" : "text-foreground"
                          )}>
                            {trigger.status === 'PENDING' ? 'Pending...' : 
                             trigger.status === 'VOTING' ? 'Voting...' :
                             trigger.status === 'EXECUTING' ? 'Executing...' :
                             trigger.status === 'EXPIRED' ? 'Expired (No votes)' :
                             trigger.status === 'FAILED' ? 'Failed' :
                             winningAction?.description || 'N/A'}
                          </span>
                        </div>
                      </td>
                      <td className="p-4 text-right text-muted-foreground">
                        {format(new Date(trigger.createdAt), 'HH:mm:ss')}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </Layout>
  );
}
