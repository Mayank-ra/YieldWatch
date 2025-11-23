import { Layout } from '@/components/layout';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Plus, Trash2, Settings, Loader2, Zap } from 'lucide-react';
import { toast } from 'sonner';

interface TriggerRule {
  id: number;
  name: string;
  trigger_type: string;
  parameters: any;
  vote_options: string[];
  is_active: boolean;
  created_at: string;
}

const API_BASE = '';

async function fetchRules(): Promise<TriggerRule[]> {
  const response = await fetch(`${API_BASE}/api/rules`);
  if (!response.ok) throw new Error('Failed to fetch rules');
  return response.json();
}

async function createRule(rule: any): Promise<TriggerRule> {
  try {
    console.log('Creating rule with API_BASE:', API_BASE);
    console.log('Full URL:', `${API_BASE}/api/rules`);
    console.log('Rule data:', JSON.stringify(rule, null, 2));
    
    const response = await fetch(`${API_BASE}/api/rules`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(rule),
    });
    
    console.log('Response status:', response.status);
    console.log('Response ok:', response.ok);
    
    if (!response.ok) {
      const errorData = await response.json();
      console.error('Rule creation failed:', errorData);
      throw new Error(errorData.detail?.[0]?.msg || errorData.detail || 'Failed to create rule');
    }
    return response.json();
  } catch (error) {
    console.error('Network or fetch error:', error);
    throw error;
  }
}

async function deleteRule(id: number): Promise<void> {
  const response = await fetch(`${API_BASE}/api/rules/${id}`, { method: 'DELETE' });
  if (!response.ok) throw new Error('Failed to delete rule');
}

export default function ManageTriggers() {
  const queryClient = useQueryClient();
  const { data: rules = [], isLoading } = useQuery({
    queryKey: ['rules'],
    queryFn: fetchRules,
  });

  const [ruleType, setRuleType] = useState<string>('YIELD');
  const [ruleName, setRuleName] = useState('');
  
  // Yield filter mode: 'legacy' (min_apy) or 'risk_premium'
  const [filterMode, setFilterMode] = useState<'legacy' | 'risk_premium'>('risk_premium');
  const [minApy, setMinApy] = useState('10');
  const [minRiskPremium, setMinRiskPremium] = useState('2.0');
  const [benchmarkRate, setBenchmarkRate] = useState('US10Y');
  const [chain, setChain] = useState('');
  const [token, setToken] = useState('');
  const [minTvl, setMinTvl] = useState('1000000');
  
  // Advanced safety filters
  const [maxPegDeviation, setMaxPegDeviation] = useState('0.5');
  const [arbMode, setArbMode] = useState(false);
  const [minProtocolAge, setMinProtocolAge] = useState('7');
  const [requireAudit, setRequireAudit] = useState(false);
  const [allowRisky, setAllowRisky] = useState(false);
  
  const [protocolSlug, setProtocolSlug] = useState('');
  const [maxTvlDrop, setMaxTvlDrop] = useState('20');
  
  const [protocol, setProtocol] = useState('');
  const [healthFactorThreshold, setHealthFactorThreshold] = useState('1.2');
  
  const [tokenAddress, setTokenAddress] = useState('');
  const [thresholdPrice, setThresholdPrice] = useState('1.0');
  
  const [voteOptionA, setVoteOptionA] = useState('Farm It');
  const [voteOptionB, setVoteOptionB] = useState('Ignore');

  const createMutation = useMutation({
    mutationFn: createRule,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['rules'] });
      queryClient.invalidateQueries({ queryKey: ['triggers'] });
      toast.success('Trigger rule created!', {
        description: 'Analytics engine is scanning for opportunities now. Check the Live Feed for new triggers.',
        icon: <Zap className="w-4 h-4 text-foreground" />,
      });
      // Reset form
      setRuleName('');
      setFilterMode('risk_premium');
      setMinApy('10');
      setMinRiskPremium('2.0');
      setBenchmarkRate('US10Y');
      setChain('');
      setToken('');
      setVoteOptionA('Farm It');
      setVoteOptionB('Ignore');
    },
    onError: (error: Error) => {
      console.error('Create rule error:', error);
      toast.error(error.message || 'Failed to create trigger rule');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: deleteRule,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['rules'] });
      toast.success('Trigger rule deleted');
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();

    let parameters: any = {};
    
    if (ruleType === 'YIELD') {
      if (filterMode === 'risk_premium') {
        parameters = {
          min_risk_premium: parseFloat(minRiskPremium),
          benchmark_rate: benchmarkRate,
          min_tvl: parseFloat(minTvl),
          chain: chain || null,
          token: token || null,
          max_peg_deviation: parseFloat(maxPegDeviation) / 100,
          arb_mode: arbMode,
          min_protocol_age_days: parseInt(minProtocolAge),
          require_audit: requireAudit,
          allow_risky_opportunities: allowRisky,
        };
      } else {
        parameters = {
          min_apy: parseFloat(minApy),
          min_tvl: parseFloat(minTvl),
          chain: chain || null,
          token: token || null,
          max_peg_deviation: parseFloat(maxPegDeviation) / 100,
          arb_mode: arbMode,
          min_protocol_age_days: parseInt(minProtocolAge),
          require_audit: requireAudit,
          allow_risky_opportunities: allowRisky,
        };
      }
    } else if (ruleType === 'RISK_TVL') {
      parameters = {
        protocol_slug: protocolSlug,
        max_tvl_drop_percent: parseFloat(maxTvlDrop),
        max_peg_deviation: parseFloat(maxPegDeviation) / 100,
        arb_mode: arbMode,
        min_protocol_age_days: parseInt(minProtocolAge),
        require_audit: requireAudit,
        allow_risky_opportunities: allowRisky,
      };
    } else if (ruleType === 'LIQUIDATION') {
      parameters = {
        protocol: protocol,
        health_factor_threshold: parseFloat(healthFactorThreshold),
        max_peg_deviation: parseFloat(maxPegDeviation) / 100,
        arb_mode: arbMode,
        min_protocol_age_days: parseInt(minProtocolAge),
        require_audit: requireAudit,
        allow_risky_opportunities: allowRisky,
      };
    } else if (ruleType === 'PEG') {
      parameters = {
        token_address: tokenAddress,
        threshold_price: parseFloat(thresholdPrice),
        max_peg_deviation: parseFloat(maxPegDeviation) / 100,
        arb_mode: arbMode,
        min_protocol_age_days: parseInt(minProtocolAge),
        require_audit: requireAudit,
        allow_risky_opportunities: allowRisky,
      };
    } else if (ruleType === 'HACK') {
      parameters = {
        max_peg_deviation: parseFloat(maxPegDeviation) / 100,
        arb_mode: arbMode,
        min_protocol_age_days: parseInt(minProtocolAge),
        require_audit: requireAudit,
        allow_risky_opportunities: allowRisky,
      };
    }

    createMutation.mutate({
      name: ruleName,
      trigger_type: ruleType,
      parameters,
      vote_options: [voteOptionA, voteOptionB],
      is_active: true,
    });
  };

  return (
    <Layout>
      <div className="space-y-8">
        <div className="flex items-end justify-between border-b pb-6 mb-2">
          <div>
            <h2 className="text-2xl font-semibold text-foreground mb-1">Manage Triggers</h2>
            <p className="text-muted-foreground text-sm">
              Configure custom trigger rules for the analytics engine
            </p>
          </div>
          <Settings className="w-5 h-5 text-muted-foreground" />
        </div>

        {/* Rule Builder Form */}
        <Card className="border shadow-sm">
          <CardHeader>
            <CardTitle className="text-lg font-semibold">Create New Rule</CardTitle>
            <CardDescription>Define a custom trigger rule with parameters and voting options</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="space-y-2">
                  <Label htmlFor="ruleName" className="text-sm font-medium">Rule Name</Label>
                  <Input
                    id="ruleName"
                    value={ruleName}
                    onChange={(e) => setRuleName(e.target.value)}
                    placeholder="e.g., Safe Stablecoin Farm"
                    required
                    data-testid="input-rule-name"
                  />
                </div>

                <div className="space-y-2">
                  <Label htmlFor="ruleType" className="text-sm font-medium">Trigger Type</Label>
                  <Select value={ruleType} onValueChange={setRuleType}>
                    <SelectTrigger data-testid="select-trigger-type">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="YIELD">🟢 Yield Opportunity</SelectItem>
                      <SelectItem value="RISK_TVL">🔴 TVL Risk</SelectItem>
                      <SelectItem value="LIQUIDATION">⚠️ Liquidation Alert</SelectItem>
                      <SelectItem value="PEG">💱 Peg Deviation</SelectItem>
                      <SelectItem value="HACK">🚨 Hack Detection</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              {ruleType === 'YIELD' && (
                <div className="border rounded-lg p-5 space-y-4 bg-muted/30">
                  <div className="flex items-center justify-between">
                    <h4 className="text-sm font-semibold">Yield Parameters</h4>
                    <div className="flex gap-2 bg-background/50 p-1 rounded">
                      <button
                        type="button"
                        onClick={() => setFilterMode('risk_premium')}
                        className={`px-3 py-1 text-xs rounded transition-colors ${
                          filterMode === 'risk_premium' 
                            ? 'bg-primary text-foreground-foreground' 
                            : 'text-muted-foreground hover:text-foreground'
                        }`}
                        data-testid="button-filter-mode-risk-premium"
                      >
                        ✨ Risk Premium
                      </button>
                      <button
                        type="button"
                        onClick={() => setFilterMode('legacy')}
                        className={`px-3 py-1 text-xs rounded transition-colors ${
                          filterMode === 'legacy' 
                            ? 'bg-primary text-foreground-foreground' 
                            : 'text-muted-foreground hover:text-foreground'
                        }`}
                        data-testid="button-filter-mode-legacy"
                      >
                        Legacy APY
                      </button>
                    </div>
                  </div>

                  {filterMode === 'risk_premium' && (
                    <div className="bg-background/30 p-3 rounded mb-3 border border/10">
                      <p className="text-xs text-muted-foreground font-mono">
                        💡 <strong className="text-foreground">Smart Filtering:</strong> Find DeFi yields that pay a meaningful premium over risk-free US Treasury rates. 
                        Example: A 6.5% DeFi yield = <strong className="text-green-400">+2.3% premium</strong> when 10Y Treasuries pay 4.2%.
                      </p>
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {filterMode === 'risk_premium' ? (
                      <>
                        <div className="space-y-2">
                          <Label htmlFor="minRiskPremium" className="text-sm font-medium">
                            Min Risk Premium (%)
                            <span className="text-muted-foreground ml-1">*</span>
                          </Label>
                          <Input
                            id="minRiskPremium"
                            type="number"
                            step="0.1"
                            value={minRiskPremium}
                            onChange={(e) => setMinRiskPremium(e.target.value)}
                            required
                            data-testid="input-min-risk-premium"
                            className=""
                            placeholder="e.g., 2.0"
                          />
                          <p className="text-xs text-muted-foreground">Spread above risk-free rate</p>
                        </div>
                        <div className="space-y-2">
                          <Label htmlFor="benchmarkRate" className="text-sm font-medium">
                            Benchmark Rate
                            <span className="text-muted-foreground ml-1">*</span>
                          </Label>
                          <Select value={benchmarkRate} onValueChange={setBenchmarkRate}>
                            <SelectTrigger data-testid="select-benchmark-rate">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              <SelectItem value="US1M">🏦 US 1-Month Treasury</SelectItem>
                              <SelectItem value="US3M">🏦 US 3-Month Treasury</SelectItem>
                              <SelectItem value="US6M">🏦 US 6-Month Treasury</SelectItem>
                              <SelectItem value="US1Y">🏦 US 1-Year Treasury</SelectItem>
                              <SelectItem value="US2Y">🏦 US 2-Year Treasury</SelectItem>
                              <SelectItem value="US5Y">🏦 US 5-Year Treasury</SelectItem>
                              <SelectItem value="US7Y">🏦 US 7-Year Treasury</SelectItem>
                              <SelectItem value="US10Y">🏦 US 10-Year Treasury (Default)</SelectItem>
                              <SelectItem value="US30Y">🏦 US 30-Year Treasury</SelectItem>
                            </SelectContent>
                          </Select>
                          <p className="text-xs text-muted-foreground">Risk-free rate source (Pyth Network)</p>
                        </div>
                      </>
                    ) : (
                      <div className="space-y-2">
                        <Label htmlFor="minApy" className="text-sm font-medium">
                          Min APY (%)
                          <span className="text-muted-foreground ml-1">*</span>
                        </Label>
                        <Input
                          id="minApy"
                          type="number"
                          step="0.1"
                          value={minApy}
                          onChange={(e) => setMinApy(e.target.value)}
                          required
                          data-testid="input-min-apy"
                          className=""
                          placeholder="e.g., 10.0"
                        />
                        <p className="text-xs text-muted-foreground">Absolute APY threshold</p>
                      </div>
                    )}
                    <div className="space-y-2">
                      <Label htmlFor="minTvl" className="text-sm font-medium">Min TVL ($)</Label>
                      <Input
                        id="minTvl"
                        type="number"
                        value={minTvl}
                        onChange={(e) => setMinTvl(e.target.value)}
                        data-testid="input-min-tvl"
                        className=""
                        placeholder="e.g., 1000000"
                      />
                      <p className="text-xs text-muted-foreground">Minimum total value locked</p>
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="chain" className="text-sm font-medium">Chain (Optional)</Label>
                      <Input
                        id="chain"
                        value={chain}
                        onChange={(e) => setChain(e.target.value)}
                        placeholder="e.g., Arbitrum, Optimism"
                        data-testid="input-chain"
                        className=""
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="token" className="text-sm font-medium">Token (Optional)</Label>
                      <Input
                        id="token"
                        value={token}
                        onChange={(e) => setToken(e.target.value)}
                        placeholder="e.g., USDC, ETH"
                        data-testid="input-token"
                        className=""
                      />
                    </div>
                  </div>

                  {/* Advanced Safety Filters */}
                  <div className="border-t border/10 pt-4 mt-4">
                    <h5 className="text-xs text-muted-foreground mb-3">⚡ Advanced Safety Filters</h5>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <Label htmlFor="maxPegDeviation" className="text-sm font-medium">
                          Max Peg Deviation (%)
                        </Label>
                        <Input
                          id="maxPegDeviation"
                          type="number"
                          step="0.1"
                          value={maxPegDeviation}
                          onChange={(e) => setMaxPegDeviation(e.target.value)}
                          className=""
                          placeholder="0.5"
                        />
                        <p className="text-xs text-muted-foreground">Stablecoin depeg threshold</p>
                      </div>
                      <div className="space-y-2">
                        <Label htmlFor="minProtocolAge" className="text-sm font-medium">
                          Min Pool Age (days)
                        </Label>
                        <Input
                          id="minProtocolAge"
                          type="number"
                          value={minProtocolAge}
                          onChange={(e) => setMinProtocolAge(e.target.value)}
                          className=""
                          placeholder="7"
                        />
                        <p className="text-xs text-muted-foreground">Filter pools younger than this (7-30 days optimal for DeFi)</p>
                      </div>
                      <div className="space-y-2 flex items-center gap-2">
                        <input
                          id="arbMode"
                          type="checkbox"
                          checked={arbMode}
                          onChange={(e) => setArbMode(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label htmlFor="arbMode" className="text-xs cursor-pointer">
                          ⚡ Arbitrage Mode (flag peg deviations as opportunities, not risks)
                        </Label>
                      </div>
                      <div className="space-y-2 flex items-center gap-2">
                        <input
                          id="requireAudit"
                          type="checkbox"
                          checked={requireAudit}
                          onChange={(e) => setRequireAudit(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label htmlFor="requireAudit" className="text-xs cursor-pointer">
                          Require Audited Protocols Only
                        </Label>
                      </div>
                      <div className="space-y-2 flex items-center gap-2 md:col-span-2">
                        <input
                          id="allowRisky"
                          type="checkbox"
                          checked={allowRisky}
                          onChange={(e) => setAllowRisky(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label htmlFor="allowRisky" className="text-xs cursor-pointer">
                          Allow Risky Opportunities (pools with 1-2 warnings)
                        </Label>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {ruleType === 'RISK_TVL' && (
                <div className="border border-destructive/20 p-4 space-y-4 bg-destructive/5">
                  <h4 className="text-sm text-destructive">TVL Risk Parameters</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="protocolSlug" className="text-sm font-medium">Protocol Slug</Label>
                      <Input
                        id="protocolSlug"
                        value={protocolSlug}
                        onChange={(e) => setProtocolSlug(e.target.value)}
                        placeholder="e.g., aave-v3"
                        required
                        data-testid="input-protocol-slug"
                        className=""
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="maxTvlDrop" className="text-sm font-medium">Max TVL Drop (%)</Label>
                      <Input
                        id="maxTvlDrop"
                        type="number"
                        step="0.1"
                        value={maxTvlDrop}
                        onChange={(e) => setMaxTvlDrop(e.target.value)}
                        required
                        data-testid="input-max-tvl-drop"
                        className=""
                      />
                    </div>
                  </div>

                  {/* Advanced Safety Filters for RISK_TVL */}
                  <div className="border-t pt-4 mt-4">
                    <h5 className="text-sm font-medium text-muted-foreground mb-3">Advanced Safety Filters</h5>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Max Peg Deviation (%)</Label>
                        <Input
                          type="number"
                          step="0.1"
                          value={maxPegDeviation}
                          onChange={(e) => setMaxPegDeviation(e.target.value)}
                          placeholder="0.5"
                        />
                        <p className="text-xs text-muted-foreground">Stablecoin depeg threshold</p>
                      </div>
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Min Pool Age (days)</Label>
                        <Input
                          type="number"
                          value={minProtocolAge}
                          onChange={(e) => setMinProtocolAge(e.target.value)}
                          placeholder="7"
                        />
                        <p className="text-xs text-muted-foreground">Filter pools younger than this (7-30 days optimal for DeFi)</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={arbMode}
                          onChange={(e) => setArbMode(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Arbitrage Mode</Label>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={requireAudit}
                          onChange={(e) => setRequireAudit(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Require Audited Protocols</Label>
                      </div>
                      <div className="flex items-center gap-2 md:col-span-2">
                        <input
                          type="checkbox"
                          checked={allowRisky}
                          onChange={(e) => setAllowRisky(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Allow Risky Opportunities</Label>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {ruleType === 'LIQUIDATION' && (
                <div className="border border-yellow-500/20 p-4 space-y-4 bg-yellow-500/5">
                  <h4 className="text-sm text-yellow-500">Liquidation Parameters</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="protocol" className="text-sm font-medium">Protocol</Label>
                      <Input
                        id="protocol"
                        value={protocol}
                        onChange={(e) => setProtocol(e.target.value)}
                        placeholder="e.g., Compound"
                        required
                        data-testid="input-protocol"
                        className=""
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="healthFactorThreshold" className="text-sm font-medium">Health Factor Threshold</Label>
                      <Input
                        id="healthFactorThreshold"
                        type="number"
                        step="0.01"
                        value={healthFactorThreshold}
                        onChange={(e) => setHealthFactorThreshold(e.target.value)}
                        required
                        data-testid="input-health-factor"
                        className=""
                      />
                    </div>
                  </div>

                  {/* Advanced Safety Filters for LIQUIDATION */}
                  <div className="border-t pt-4 mt-4">
                    <h5 className="text-sm font-medium text-muted-foreground mb-3">Advanced Safety Filters</h5>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Max Peg Deviation (%)</Label>
                        <Input
                          type="number"
                          step="0.1"
                          value={maxPegDeviation}
                          onChange={(e) => setMaxPegDeviation(e.target.value)}
                          placeholder="0.5"
                        />
                        <p className="text-xs text-muted-foreground">Stablecoin depeg threshold</p>
                      </div>
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Min Pool Age (days)</Label>
                        <Input
                          type="number"
                          value={minProtocolAge}
                          onChange={(e) => setMinProtocolAge(e.target.value)}
                          placeholder="7"
                        />
                        <p className="text-xs text-muted-foreground">Filter pools younger than this (7-30 days optimal for DeFi)</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={arbMode}
                          onChange={(e) => setArbMode(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Arbitrage Mode</Label>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={requireAudit}
                          onChange={(e) => setRequireAudit(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Require Audited Protocols</Label>
                      </div>
                      <div className="flex items-center gap-2 md:col-span-2">
                        <input
                          type="checkbox"
                          checked={allowRisky}
                          onChange={(e) => setAllowRisky(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Allow Risky Opportunities</Label>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {ruleType === 'PEG' && (
                <div className="border border-blue-500/20 p-4 space-y-4 bg-blue-500/5">
                  <h4 className="text-sm text-blue-500">Peg Deviation Parameters</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="tokenAddress" className="text-sm font-medium">Token Address</Label>
                      <Input
                        id="tokenAddress"
                        value={tokenAddress}
                        onChange={(e) => setTokenAddress(e.target.value)}
                        placeholder="0x..."
                        required
                        data-testid="input-token-address"
                        className=""
                      />
                    </div>
                    <div className="space-y-2">
                      <Label htmlFor="thresholdPrice" className="text-sm font-medium">Threshold Price ($)</Label>
                      <Input
                        id="thresholdPrice"
                        type="number"
                        step="0.01"
                        value={thresholdPrice}
                        onChange={(e) => setThresholdPrice(e.target.value)}
                        required
                        data-testid="input-threshold-price"
                        className=""
                      />
                    </div>
                  </div>

                  {/* Advanced Safety Filters for PEG */}
                  <div className="border-t pt-4 mt-4">
                    <h5 className="text-sm font-medium text-muted-foreground mb-3">Advanced Safety Filters</h5>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Max Peg Deviation (%)</Label>
                        <Input
                          type="number"
                          step="0.1"
                          value={maxPegDeviation}
                          onChange={(e) => setMaxPegDeviation(e.target.value)}
                          placeholder="0.5"
                        />
                        <p className="text-xs text-muted-foreground">Stablecoin depeg threshold</p>
                      </div>
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Min Pool Age (days)</Label>
                        <Input
                          type="number"
                          value={minProtocolAge}
                          onChange={(e) => setMinProtocolAge(e.target.value)}
                          placeholder="7"
                        />
                        <p className="text-xs text-muted-foreground">Filter pools younger than this (7-30 days optimal for DeFi)</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={arbMode}
                          onChange={(e) => setArbMode(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Arbitrage Mode</Label>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={requireAudit}
                          onChange={(e) => setRequireAudit(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Require Audited Protocols</Label>
                      </div>
                      <div className="flex items-center gap-2 md:col-span-2">
                        <input
                          type="checkbox"
                          checked={allowRisky}
                          onChange={(e) => setAllowRisky(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Allow Risky Opportunities</Label>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {ruleType === 'HACK' && (
                <div className="border border-red-500/20 p-4 space-y-4 bg-red-500/5">
                  <h4 className="text-sm text-red-500">Hack Detection Parameters</h4>
                  <p className="text-sm text-muted-foreground">
                    This rule type monitors for security incidents automatically. No additional parameters required.
                  </p>

                  {/* Advanced Safety Filters for HACK */}
                  <div className="border-t pt-4 mt-4">
                    <h5 className="text-sm font-medium text-muted-foreground mb-3">Advanced Safety Filters</h5>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Max Peg Deviation (%)</Label>
                        <Input
                          type="number"
                          step="0.1"
                          value={maxPegDeviation}
                          onChange={(e) => setMaxPegDeviation(e.target.value)}
                          placeholder="0.5"
                        />
                        <p className="text-xs text-muted-foreground">Stablecoin depeg threshold</p>
                      </div>
                      <div className="space-y-2">
                        <Label className="text-sm font-medium">Min Pool Age (days)</Label>
                        <Input
                          type="number"
                          value={minProtocolAge}
                          onChange={(e) => setMinProtocolAge(e.target.value)}
                          placeholder="7"
                        />
                        <p className="text-xs text-muted-foreground">Filter pools younger than this (7-30 days optimal for DeFi)</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={arbMode}
                          onChange={(e) => setArbMode(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Arbitrage Mode</Label>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={requireAudit}
                          onChange={(e) => setRequireAudit(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Require Audited Protocols</Label>
                      </div>
                      <div className="flex items-center gap-2 md:col-span-2">
                        <input
                          type="checkbox"
                          checked={allowRisky}
                          onChange={(e) => setAllowRisky(e.target.checked)}
                          className="w-4 h-4"
                        />
                        <Label className="text-sm cursor-pointer">Allow Risky Opportunities</Label>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              <div className="border border-border p-4 space-y-4">
                <h4 className="text-sm text-foreground">Voting Options</h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="space-y-2">
                    <Label htmlFor="voteA" className="text-sm font-medium">Option A</Label>
                    <Input
                      id="voteA"
                      value={voteOptionA}
                      onChange={(e) => setVoteOptionA(e.target.value)}
                      data-testid="input-vote-option-a"
                      className=""
                    />
                  </div>
                  <div className="space-y-2">
                    <Label htmlFor="voteB" className="text-sm font-medium">Option B</Label>
                    <Input
                      id="voteB"
                      value={voteOptionB}
                      onChange={(e) => setVoteOptionB(e.target.value)}
                      data-testid="input-vote-option-b"
                      className=""
                    />
                  </div>
                </div>
              </div>

              <Button
                type="submit"
                disabled={createMutation.isPending || !ruleName}
                className="w-full bg-primary text-black hover:bg-primary/90 font-bold"
                data-testid="button-create-rule"
              >
                {createMutation.isPending ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    Scanning DeFi protocols...
                  </>
                ) : (
                  <>
                    <Plus className="w-4 h-4 mr-2" />
                    Create Trigger Rule
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Active Rules List */}
        <div>
          <h3 className="text-xl font-bold text-white mb-4 tracking-wider">Active Rules ({isLoading ? '...' : rules.length})</h3>
          {isLoading ? (
            <div className="flex items-center justify-center py-12 text-foreground font-mono">
              <Loader2 className="w-5 h-5 mr-3 animate-spin" />
              <span>Loading trigger rules...</span>
            </div>
          ) : rules.length === 0 ? (
            <Card className="bg-card/50 border-dashed">
              <CardContent className="py-12 text-center text-muted-foreground">
                <Settings className="w-12 h-12 mx-auto mb-3 opacity-50" />
                <p className="">No trigger rules configured yet</p>
                <p className="text-sm mt-1">Create your first rule above to start automating triggers</p>
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {rules.map((rule) => (
                <Card key={rule.id} className="bg-card border-border" data-testid={`rule-card-${rule.id}`}>
                  <CardHeader>
                    <div className="flex justify-between items-start">
                      <div>
                        <CardTitle className="text-lg text-foreground">{rule.name}</CardTitle>
                        <CardDescription className="mt-1 text-xs">
                          {rule.trigger_type.replace('_', ' ')}
                        </CardDescription>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => deleteMutation.mutate(rule.id)}
                        className="text-destructive hover:text-destructive hover:bg-destructive/10"
                        data-testid={`button-delete-${rule.id}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <div className="bg-muted/30 p-3 text-xs space-y-1">
                      {Object.entries(rule.parameters).map(([key, value]) => (
                        <div key={key} className="flex justify-between">
                          <span className="text-muted-foreground">{key}:</span>
                          <span className="text-foreground">{String(value)}</span>
                        </div>
                      ))}
                    </div>
                    <div className="flex gap-2">
                      {rule.vote_options.map((option, idx) => (
                        <div key={idx} className="flex-1 border border/30 px-2 py-1 text-center text-xs text-foreground">
                          {option}
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}
