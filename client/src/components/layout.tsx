import { Link, useLocation } from "wouter";
import { LayoutDashboard, History, Activity, Zap, ShieldAlert, Network, LogOut, User, Settings } from "lucide-react";
import { cn } from '@/lib/utils';
import { useAuth } from '@/lib/auth-context';
import { Button } from '@/components/ui/button';

export function Layout({ children }: { children: React.ReactNode }) {
  const [location, setLocation] = useLocation();
  const { status, user, walletAddress, logout, login } = useAuth();

  const NavItem = ({ href, icon: Icon, label }: { href: string, icon: any, label: string }) => {
    const isActive = location === href;
    return (
      <Link href={href}>
        <button
          className={cn(
            "flex items-center gap-3 px-4 py-2.5 w-full text-left transition-all duration-150 rounded-lg mx-2",
            isActive 
              ? "bg-foreground text-background font-medium" 
              : "text-muted-foreground hover:text-foreground hover:bg-muted/50"
          )}
          data-testid={`nav-${label.toLowerCase().replace(' ', '-')}`}
        >
          <Icon className="w-4 h-4" />
          <span className="text-sm">{label}</span>
        </button>
      </Link>
    );
  };

  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col md:flex-row">
      {/* Sidebar */}
      <aside className="w-full md:w-64 bg-card border-b md:border-b-0 md:border-r border-border flex-shrink-0 flex flex-col">
        <div className="p-6 border-b border-border">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-foreground rounded-lg flex items-center justify-center">
              <Zap className="text-background w-5 h-5 fill-current" />
            </div>
            <h1 className="text-xl font-semibold text-foreground">
              Trigger Bot
            </h1>
          </div>
          <p className="mt-2 text-xs text-muted-foreground">
            DeFi Analytics & Governance
          </p>
        </div>

        <nav className="flex-1 py-4 space-y-1">
          <NavItem href="/" icon={LayoutDashboard} label="Live Feed" />
          <NavItem href="/history" icon={History} label="History" />
          <NavItem href="/manage" icon={Settings} label="Manage" />
          <NavItem href="/api" icon={Network} label="API Hub" />
        </nav>

        <div className="p-4 border-t border-border space-y-3">
          {status === 'logged-in' && user ? (
            <div className="space-y-3">
              <div className="bg-muted/50 border rounded-lg p-3">
                <div className="flex items-center gap-2 mb-1.5">
                  <div className="w-2 h-2 bg-green-500 rounded-full"></div>
                  <span className="text-xs font-medium text-foreground">Connected</span>
                </div>
                <div className="text-xs text-muted-foreground break-all">
                  {walletAddress ? `${walletAddress.slice(0, 6)}...${walletAddress.slice(-4)}` : user.email || 'User'}
                </div>
              </div>
              <Button 
                onClick={logout}
                variant="outline" 
                size="sm" 
                className="w-full"
                data-testid="button-disconnect"
              >
                <LogOut className="w-4 h-4 mr-2" />
                Disconnect
              </Button>
            </div>
          ) : (
            <Button 
              onClick={() => setLocation('/login')}
              className="w-full bg-foreground hover:bg-foreground/90 text-background"
              data-testid="button-connect"
            >
              <User className="w-4 h-4 mr-2" />
              Connect Wallet
            </Button>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto h-screen bg-background">
        <div className="max-w-7xl mx-auto p-6 md:p-10">
           {children}
        </div>
      </main>
    </div>
  );
}
