import { useEffect } from 'react';
import { useLocation } from 'wouter';
import { useAuth } from '../lib/auth-context';
import { Button } from '../components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';

export function LoginPage() {
  const { status, login, user } = useAuth();
  const [, setLocation] = useLocation();

  useEffect(() => {
    if (status === 'logged-in' && user) {
      setLocation('/');
    }
  }, [status, user, setLocation]);

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-br from-slate-950 via-purple-950 to-slate-950">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,rgba(120,119,198,0.1),transparent_50%)]" />
      
      <Card className="w-full max-w-md relative z-10 bg-slate-900/50 backdrop-blur-xl border-purple-500/20">
        <CardHeader className="text-center space-y-4">
          <div className="mx-auto w-16 h-16 bg-gradient-to-br from-purple-500 to-pink-500 rounded-lg flex items-center justify-center">
            <svg className="w-10 h-10 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
            </svg>
          </div>
          
          <div>
            <CardTitle className="text-3xl font-bold bg-gradient-to-r from-purple-400 to-pink-400 bg-clip-text text-transparent">
              DeFi Trigger Bot
            </CardTitle>
            <CardDescription className="text-slate-400 mt-2">
              Community-driven DeFi governance dashboard
            </CardDescription>
          </div>
        </CardHeader>

        <CardContent className="space-y-6">
          <div className="space-y-4">
            <div className="text-sm text-slate-300 space-y-2">
              <p className="flex items-center gap-2">
                <span className="text-green-400">✓</span>
                Monitor DeFi opportunities & risks 24/7
              </p>
              <p className="flex items-center gap-2">
                <span className="text-green-400">✓</span>
                Vote on triggers with your wallet
              </p>
              <p className="flex items-center gap-2">
                <span className="text-green-400">✓</span>
                Receive Telegram notifications instantly
              </p>
            </div>

            <div className="pt-4 border-t border-purple-500/20">
              <Button
                onClick={login}
                disabled={status === 'in-progress' || status === 'initializing'}
                className="w-full bg-gradient-to-r from-purple-500 to-pink-500 hover:from-purple-600 hover:to-pink-600 text-white font-semibold py-6 text-lg"
                data-testid="button-connect-wallet"
              >
                {status === 'in-progress' || status === 'initializing' ? (
                  <span className="flex items-center gap-2">
                    <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                    </svg>
                    Connecting...
                  </span>
                ) : (
                  <span className="flex items-center gap-2">
                    <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                    </svg>
                    Connect Wallet to Continue
                  </span>
                )}
              </Button>
              
              <p className="text-xs text-slate-500 text-center mt-3">
                Powered by Privy • Supports Email, Google, Twitter, Wallets & more
              </p>
            </div>
          </div>

          <div className="text-center text-xs text-slate-500">
            <p>By connecting, you agree to participate in community governance</p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
