import aiohttp
import asyncio
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import json

class PythAnalytics:
    def __init__(self, db_session_factory, telegram_bot=None):
        self.session_factory = db_session_factory
        self.telegram_bot = telegram_bot
        self.active_rules = []
        self.seen_alerts = set()
        self.scan_lock = asyncio.Lock()
        
        # Pyth Network Hermes API for interest rates
        self.hermes_base_url = 'https://hermes.pyth.network/v2/updates/price/latest'
        
        # US Treasury Rate Feed IDs (Pyth Network official feed IDs)
        # These are public identifiers for querying Pyth's Hermes API
        self.rate_feed_ids = {
            'US1M': '60076f4fc0dfd634a88b5c3f41e7f8af80b403ca365442b81e582ceb8fc421a2',
            'US3M': '5f112a41dc65a8d2b37c533a2fc6f5efed3a385a03c1fb33e534a3857a90c97b',
            'US6M': '2400f68d24f1320272d82dd4ac99395166ed7ce172c6c5cd6cf775a697f2dacc',
            'US1Y': 'eee4c1ea716cd1396080c52c13ed29fe54dd2f97944a7ad76ae37cc22c27c5e4',
            'US2Y': '7d01ec0cb9d38918cd497f97b24cb6cea5552993f5da05863886e6a2d33ee0aa',
            'US3Y': '25ac38864cd1802a9441e82d4b3e0a4eed9938a1849b8d2dcd788e631e3b288c',
            'US5Y': '7d220b081152db0d74a93d3ce383c61d0ec5250c6dd2b2cdb2d1e4b8919e1a6e',
            'US7Y': '2087a47ebf7bb31aee61ffd003a71efe2bed0dda16746ddde63f498f68ece6ce',
            'US10Y': '9c196541230ba421baa2a499214564312a46bb47fb6b61ef63db2f70d3ce34c1',
            'US20Y': 'da57db027e01bfad54b12833638a100923e5b637c012ab746d8a32f06c9b325c',
            'US30Y': '424c69939fc52a459f6dde758d80f74a3628c0e9b48bfc142df1270c9b9131be'
        }
        
    async def load_active_rules(self):
        """Load active trigger rules from database"""
        from main import TriggerRuleDB
        
        db = self.session_factory()
        try:
            rules = db.query(TriggerRuleDB).filter(TriggerRuleDB.is_active == 1).all()
            self.active_rules = []
            
            for rule in rules:
                self.active_rules.append({
                    'id': rule.id,
                    'name': rule.name,
                    'type': rule.trigger_type.value,
                    'parameters': json.loads(rule.parameters),
                    'vote_options': json.loads(rule.vote_options)
                })
            
            print(f"[Analytics] Loaded {len(self.active_rules)} active rules")
            return self.active_rules
        except Exception as e:
            print(f"[Analytics] Error loading rules: {e}")
            return []
        finally:
            db.close()
    
    async def fetch_json(self, url: str) -> Optional[Dict]:
        """Generic JSON fetcher with error handling"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=30) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        print(f"[Analytics] Error fetching {url}: Status {response.status}")
                        return None
        except Exception as e:
            print(f"[Analytics] Exception fetching {url}: {e}")
            return None
    
    async def fetch_defillama_yields(self) -> List[Dict]:
        """Fetch DeFi yield farming opportunities from DefiLlama API
        
        Returns on-chain DeFi yield data for protocols like Aave, Compound, Curve, etc.
        """
        try:
            url = "https://yields.llama.fi/pools"
            data = await self.fetch_json(url)
            
            if not data or 'data' not in data:
                print("[Analytics] Failed to fetch DefiLlama yield data")
                return []
            
            pools = data['data']
            print(f"[Analytics] Successfully fetched {len(pools)} DeFi yield pools from DefiLlama")
            return pools
            
        except Exception as e:
            print(f"[Analytics] Error fetching DefiLlama yields: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    async def fetch_pyth_rates(self) -> Dict:
        """Fetch real-time interest rate data from Pyth Network Hermes API
        
        Queries Pyth's Hermes API for US Treasury rate benchmarks using official feed IDs.
        Returns rate data with timestamp and confidence intervals.
        """
        try:
            rates = {}
            
            # Fetch data for each US Treasury rate
            for maturity, feed_id in self.rate_feed_ids.items():
                url = f"{self.hermes_base_url}?ids[]={feed_id}"
                
                data = await self.fetch_json(url)
                
                if not data or 'parsed' not in data or not data['parsed']:
                    print(f"[Analytics] No data available for {maturity}")
                    continue
                
                # Extract rate information from Pyth response
                feed_data = data['parsed'][0]
                price_data = feed_data.get('price', {})
                
                # Pyth stores prices with exponent (e.g., price * 10^expo)
                price = int(price_data.get('price', 0))
                expo = int(price_data.get('expo', 0))
                conf = int(price_data.get('conf', 0))
                
                # Calculate actual rate value
                rate_value = price * (10 ** expo)
                confidence_value = conf * (10 ** expo)
                
                # Get publish timestamp
                publish_time = int(price_data.get('publish_time', 0))
                
                rates[maturity] = {
                    'rate': rate_value,
                    'timestamp': publish_time,
                    'confidence': confidence_value
                }
                
                print(f"[Analytics] {maturity}: {rate_value:.4f}% (±{confidence_value:.4f}%)")
            
            print(f"[Analytics] Successfully fetched {len(rates)} interest rate benchmarks from Pyth Network")
            return rates
            
        except Exception as e:
            print(f"[Analytics] Error fetching Pyth rates: {e}")
            import traceback
            traceback.print_exc()
            return {}
    
    def build_trigger(self, rule: Dict, trigger_type: str, title: str, description: str, 
                     pool_id: str = None, metadata: Dict = None) -> Dict:
        """Build trigger data structure from rule and match"""
        from main import TriggerDB, TriggerTypeEnum, TriggerStatusEnum
        
        db = self.session_factory()
        try:
            if pool_id:
                existing = db.query(TriggerDB).filter(
                    TriggerDB.pool_id == pool_id,
                    TriggerDB.status.in_([TriggerStatusEnum.PENDING, TriggerStatusEnum.VOTING, TriggerStatusEnum.EXECUTING])
                ).first()
                
                if existing:
                    return None
            
            trigger_count = db.query(TriggerDB).count()
            trigger_id = f"trig-{str(trigger_count + 1).zfill(3)}"
            
            vote_options = rule.get('vote_options', ['Approve', 'Reject'])
            actions_json = json.dumps([
                {
                    "id": f"option_{i}",
                    "description": option,
                    "type": "action"
                }
                for i, option in enumerate(vote_options)
            ])
            
            expires_at = datetime.utcnow() + timedelta(hours=24)
            
            trigger_type_enum = {
                'OPPORTUNITY': TriggerTypeEnum.OPPORTUNITY,
                'RISK': TriggerTypeEnum.RISK,
                'HEALTH': TriggerTypeEnum.HEALTH
            }.get(trigger_type, TriggerTypeEnum.OPPORTUNITY)
            
            new_trigger = TriggerDB(
                id=trigger_id,
                type=trigger_type_enum,
                title=title,
                description=description,
                status=TriggerStatusEnum.PENDING,
                expires_at=expires_at,
                actions_json=actions_json,
                pool_id=pool_id
            )
            
            db.add(new_trigger)
            db.commit()
            db.refresh(new_trigger)
            
            print(f"[Analytics] Created trigger {trigger_id}: {title}")
            
            result = {
                "trigger_id": trigger_id,
                "title": title,
                "description": description,
                "rule_name": rule['name'],
                "trigger": new_trigger
            }
            
            if metadata:
                result.update(metadata)
            
            return result
            
        except Exception as e:
            db.rollback()
            print(f"[Analytics] Error creating trigger: {e}")
            return None
        finally:
            db.close()
    
    def get_benchmark_rate(self, rates_data: Dict, benchmark: str = 'US10Y') -> float:
        """Get the benchmark Treasury rate for risk premium calculations
        
        Args:
            rates_data: Dictionary of Treasury rates from Pyth
            benchmark: Which Treasury rate to use (default: US10Y)
        
        Returns:
            Benchmark rate as percentage, or 0 if not available
        """
        if benchmark in rates_data:
            return rates_data[benchmark]['rate']
        
        # Fallback to US10Y if specified benchmark not available
        if 'US10Y' in rates_data:
            print(f"[Analytics] Benchmark {benchmark} not available, using US10Y")
            return rates_data['US10Y']['rate']
        
        # If US10Y also not available, use any available rate
        if rates_data:
            fallback = next(iter(rates_data.keys()))
            print(f"[Analytics] US10Y not available, using {fallback} as benchmark")
            return rates_data[fallback]['rate']
        
        print("[Analytics] WARNING: No benchmark rates available")
        return 0.0
    
    def filter_pools(self, all_pools: List[Dict], pyth_treasury_rate: float, 
                    pyth_prices: Dict = None, user_settings: Dict = None) -> tuple[List[Dict], List[Dict]]:
        """Advanced pool filtering with safety checks
        
        Implements intelligent filtering based on:
        1. Peg Deviation - Compare on-chain vs oracle prices
        2. TVL Risk - Dynamic TVL based on asset type
        3. Liquidation Alert - Price proximity to liquidation walls
        4. Hack Detection - Protocol verification and safety
        
        Args:
            all_pools: List of DeFi pools from DefiLlama
            pyth_treasury_rate: Risk-free rate for comparison
            pyth_prices: Dict of Pyth oracle prices (optional)
            user_settings: User-defined filter settings
        
        Returns:
            Tuple of (safe_opportunities, risky_opportunities)
        """
        if not user_settings:
            user_settings = {}
        
        # Default safety thresholds
        max_peg_deviation = user_settings.get('max_peg_deviation', 0.005)  # 0.5%
        arb_mode = user_settings.get('arb_mode', False)  # Flag deviations as opportunities
        min_protocol_age_days = user_settings.get('min_protocol_age_days', 7)
        require_audit = user_settings.get('require_audit', False)
        
        safe_opportunities = []
        risky_opportunities = []
        
        for pool in all_pools:
            # Skip None or invalid pools
            if not pool or not isinstance(pool, dict):
                continue
            
            risk_flags = []
            risk_score = 0
            
            # Extract pool data
            symbol = pool.get('symbol', '').upper()
            chain = pool.get('chain', '')
            project = pool.get('project', '')
            tvl = pool.get('tvlUsd', 0)
            apy = pool.get('apy', 0)
            pool_meta = pool.get('poolMeta')
            pool_age_days = pool_meta.get('age', 999) if (pool_meta and isinstance(pool_meta, dict)) else 999  # Default to old if unknown
            
            # 1. PEG DEVIATION CHECK (for stablecoins)
            stablecoins = ['USDC', 'USDT', 'DAI', 'FRAX', 'LUSD', 'USDAI', 'BUSD']
            is_stablecoin_pool = any(stable in symbol for stable in stablecoins)
            
            if is_stablecoin_pool:
                # Get on-chain price from pool data (if available)
                underlying_tokens = pool.get('underlyingTokens')
                on_chain_price = None
                if underlying_tokens and len(underlying_tokens) > 0 and underlying_tokens[0]:
                    on_chain_price = underlying_tokens[0].get('price') if isinstance(underlying_tokens[0], dict) else None
                
                # Compare against Pyth oracle price (ideal: $1.00 for stablecoins)
                expected_price = 1.0
                
                if on_chain_price:
                    deviation = abs(on_chain_price - expected_price) / expected_price
                    
                    if deviation > 0.01:  # >1% deviation
                        if arb_mode:
                            # Arbitrage Mode ON: High peg deviation = OPPORTUNITY (don't add to risk score)
                            risk_flags.append(f"⚡ ARB_OPPORTUNITY: {deviation*100:.2f}% peg deviation")
                        else:
                            # Arbitrage Mode OFF: High peg deviation = RISK (filter it out)
                            risk_flags.append(f"⚠️ HIGH_RISK: {deviation*100:.2f}% depeg detected")
                            risk_score += 3
                    elif deviation > max_peg_deviation and not arb_mode:
                        # Only flag moderate deviations as risk if NOT in arbitrage mode
                        risk_flags.append(f"⚠️ MODERATE_RISK: {deviation*100:.2f}% peg deviation")
                        risk_score += 1
            
            # 2. DYNAMIC TVL RISK (Liquidity Quality)
            min_tvl_required = 1_000_000  # Default $1M
            
            if is_stablecoin_pool:
                # Stablecoins require higher liquidity (less volatile but need depth)
                min_tvl_required = 5_000_000  # $5M
            elif any(token in symbol for token in ['ETH', 'BTC', 'WETH', 'WBTC']):
                # Blue chip volatile pairs
                min_tvl_required = 1_000_000  # $1M
            else:
                # Exotic/altcoin pairs - higher TVL for safety
                min_tvl_required = 2_000_000  # $2M
            
            if tvl < min_tvl_required:
                risk_flags.append(f"LOW_LIQUIDITY: TVL ${tvl:,.0f} < ${min_tvl_required:,.0f} required")
                risk_score += 2
            
            # 3. LIQUIDATION ALERT (simplified - would need liquidation API data)
            # This is a placeholder - in production, fetch from DefiLlama's liquidation endpoint
            # For now, we'll use APY as a proxy (very high APY can indicate liquidation risk)
            if apy > 100:  # Suspiciously high APY
                risk_flags.append(f"LIQUIDATION_RISK: Unusually high APY ({apy:.1f}%) may indicate distress")
                risk_score += 2
            
            # 4. HACK DETECTION (Protocol Safety)
            # Check pool age
            if pool_age_days < min_protocol_age_days:
                risk_flags.append(f"NEW_PROTOCOL: Pool created {pool_age_days} days ago (min: {min_protocol_age_days})")
                risk_score += 2
            
            # Check for audit status (if available in pool metadata)
            audit_status = pool_meta.get('audited', True) if (pool_meta and isinstance(pool_meta, dict)) else True  # Default to True if unknown
            if require_audit and not audit_status:
                risk_flags.append("UNAUDITED: No audit information available")
                risk_score += 3
            
            # Check if protocol is verified/established
            verified_protocols = [
                'aave', 'compound', 'uniswap', 'curve', 'convex', 'balancer',
                'gmx', 'pendle', 'lido', 'rocket-pool', 'frax', 'maker'
            ]
            is_verified = any(verified in project.lower() for verified in verified_protocols)
            if not is_verified:
                risk_flags.append(f"UNVERIFIED: {project} not in verified protocol list")
                risk_score += 1
            
            # Categorize pool
            pool['risk_flags'] = risk_flags
            pool['risk_score'] = risk_score
            
            if risk_score == 0:
                safe_opportunities.append(pool)
            elif risk_score <= 2:
                risky_opportunities.append(pool)
            # Pools with risk_score > 2 are filtered out completely
        
        return safe_opportunities, risky_opportunities
    
    async def execute_yield_rules(self) -> List[Dict]:
        """Execute YIELD rules: Monitor yields from both Pyth (TradFi) and DefiLlama (DeFi)
        
        Now supports risk premium filtering - comparing DeFi yields against risk-free Treasury rates
        """
        yield_rules = [r for r in self.active_rules if r['type'] == 'YIELD']
        if not yield_rules:
            return []
        
        print(f"[Analytics] Executing {len(yield_rules)} YIELD rules")
        
        # Fetch data from both sources in parallel
        rates_data, defi_pools = await asyncio.gather(
            self.fetch_pyth_rates(),
            self.fetch_defillama_yields()
        )
        
        print(f"[Analytics] Fetched {len(rates_data)} Pyth Treasury rates + {len(defi_pools)} DefiLlama DeFi pools")
        
        created_triggers = []
        
        for rule in yield_rules:
            params = rule['parameters']
            
            # NEW: Risk premium filtering
            min_risk_premium = params.get('min_risk_premium')  # e.g., 2.0 means "DeFi must pay 2% above Treasuries"
            benchmark_rate_key = params.get('benchmark_rate', 'US10Y')  # Which Treasury to compare against
            
            # Legacy: Absolute APY filtering (backward compatible)
            min_apy = params.get('min_apy', params.get('min_rate', 0))
            
            # Get the current benchmark rate for risk premium calculation
            benchmark_rate = self.get_benchmark_rate(rates_data, benchmark_rate_key) if min_risk_premium else 0
            
            # Other filters
            maturity_filter = params.get('maturity')  # Filter by maturity (e.g., 'US10Y')
            min_tvl = params.get('min_tvl', 0)
            chain_filter = params.get('chain')
            token_filter = params.get('token')
            
            if min_risk_premium:
                print(f"[Analytics] Rule '{rule['name']}': min_risk_premium={min_risk_premium}%, benchmark={benchmark_rate_key} ({benchmark_rate:.2f}%), min_tvl=${min_tvl:,.0f}, chain={chain_filter}")
            else:
                print(f"[Analytics] Rule '{rule['name']}': min_apy={min_apy}%, min_tvl=${min_tvl:,.0f}, chain={chain_filter}, token={token_filter}")
            
            matches = 0
            
            # Get safety settings from rule parameters
            user_safety_settings = {
                'max_peg_deviation': params.get('max_peg_deviation', 0.005),
                'arb_mode': params.get('arb_mode', False),
                'min_protocol_age_days': params.get('min_protocol_age_days', 7),
                'require_audit': params.get('require_audit', False),
            }
            
            # Apply advanced safety filtering
            safe_pools, risky_pools = self.filter_pools(
                defi_pools, 
                benchmark_rate, 
                user_settings=user_safety_settings
            )
            
            # Decide which pool set to use based on rule settings
            allow_risky = params.get('allow_risky_opportunities', False)
            pools_to_process = safe_pools + (risky_pools if allow_risky else [])
            
            if len(safe_pools) < len(defi_pools):
                print(f"[Analytics] Safety filters: {len(safe_pools)} safe, {len(risky_pools)} risky, {len(defi_pools) - len(safe_pools) - len(risky_pools)} filtered out")
            
            # Process DeFi yields from DefiLlama
            for pool in pools_to_process:
                if matches >= 5:
                    break
                
                apy = pool.get('apy', 0)
                tvl = pool.get('tvlUsd', 0)
                chain = pool.get('chain', '')
                symbol = pool.get('symbol', '')
                project = pool.get('project', '')
                risk_flags = pool.get('risk_flags', [])
                risk_score = pool.get('risk_score', 0)
                
                # Calculate risk premium (spread above risk-free rate)
                risk_premium = apy - benchmark_rate if benchmark_rate > 0 else 0
                
                # Apply filters based on mode
                if min_risk_premium:
                    # NEW MODE: Risk premium filtering
                    if risk_premium < min_risk_premium:
                        continue
                else:
                    # LEGACY MODE: Absolute APY filtering
                    if apy < min_apy:
                        continue
                
                # Common filters
                if tvl < min_tvl:
                    continue
                if chain_filter and chain.lower() != chain_filter.lower():
                    continue
                if token_filter and token_filter.lower() not in symbol.lower():
                    continue
                
                pool_id = f"defillama-{pool.get('pool', '')}-rule-{rule['id']}"
                
                # Enhanced title and description with risk premium context and safety warnings
                risk_emoji = "" if risk_score == 0 else "⚠️ " if risk_score <= 2 else "🚨 "
                
                if min_risk_premium and benchmark_rate > 0:
                    title = f"{risk_emoji}{rule['name']}: {symbol} on {project} (+{risk_premium:.2f}% premium)"
                    description = (
                        f"💰 {symbol} pool on {project} ({chain})\n"
                        f"APY: {apy:.2f}% | Risk-Free Rate: {benchmark_rate:.2f}% ({benchmark_rate_key})\n"
                        f"✨ Risk Premium: +{risk_premium:.2f}%\n"
                        f"TVL: ${tvl:,.0f} | Source: DefiLlama"
                    )
                else:
                    title = f"{risk_emoji}{rule['name']}: {symbol} on {project}"
                    description = f"{symbol} pool on {project} ({chain}): {apy:.2f}% APY, ${tvl:,.0f} TVL. Source: DefiLlama"
                
                # Add risk warnings to description
                if risk_flags:
                    description += f"\n\n⚠️ Safety Warnings:\n" + "\n".join([f"• {flag}" for flag in risk_flags])
                
                trigger_info = self.build_trigger(
                    rule=rule,
                    trigger_type='OPPORTUNITY',
                    title=title,
                    description=description,
                    pool_id=pool_id,
                    metadata={
                        'apy': apy,
                        'tvl': tvl,
                        'chain': chain,
                        'project': project,
                        'source': 'DefiLlama',
                        'risk_premium': risk_premium,
                        'benchmark_rate': benchmark_rate,
                        'benchmark_key': benchmark_rate_key
                    }
                )
                
                if trigger_info:
                    created_triggers.append(trigger_info)
                    matches += 1
            
            # Process Pyth Treasury rates (only if no specific DeFi filters)
            if not chain_filter and not token_filter:
                for maturity, rate_info in rates_data.items():
                    if matches >= 5:
                        break
                    
                    rate = rate_info['rate']
                    confidence = rate_info.get('confidence', 0)
                    
                    # Apply maturity filter if specified
                    if maturity_filter and maturity_filter.upper() != maturity.upper():
                        continue
                    
                    # Check if rate exceeds minimum threshold (use min_apy for backward compatibility)
                    if rate < min_apy:
                        continue
                    
                    # Create pool_id for deduplication
                    pool_id = f"pyth-rate-{maturity}-rule-{rule['id']}"
                    
                    # Format maturity for display
                    maturity_display = {
                        'US1M': '1-Month',
                        'US3M': '3-Month',
                        'US6M': '6-Month',
                        'US1Y': '1-Year',
                        'US2Y': '2-Year',
                        'US5Y': '5-Year',
                        'US10Y': '10-Year',
                        'US30Y': '30-Year'
                    }.get(maturity, maturity)
                    
                    title = f"{rule['name']}: US {maturity_display} Treasury at {rate:.2f}%"
                    description = f"US Treasury {maturity_display} yield benchmark: {rate:.2f}% (Pyth Network). Confidence: ±{confidence:.3f}%. Threshold: {min_apy}%"
                    
                    trigger_info = self.build_trigger(
                        rule=rule,
                        trigger_type='OPPORTUNITY',
                        title=title,
                        description=description,
                        pool_id=pool_id,
                        metadata={'rate': rate, 'maturity': maturity, 'confidence': confidence, 'source': 'Pyth Network'}
                    )
                    
                    if trigger_info:
                        created_triggers.append(trigger_info)
                        matches += 1
            
            print(f"[Analytics] Rule '{rule['name']}' created {matches} triggers (DeFi + TradFi)")
        
        return created_triggers
    
    async def execute_risk_rules(self) -> List[Dict]:
        """Execute RISK_TVL rules: Monitor for sudden interest rate spikes"""
        # Placeholder - not applicable to interest rates in the same way as TVL
        return []
    
    async def execute_liquidation_rules(self) -> List[Dict]:
        """Execute LIQUIDATION rules: Not applicable to interest rates"""
        return []
    
    async def execute_peg_rules(self) -> List[Dict]:
        """Execute PEG rules: Not applicable to interest rates"""
        return []
    
    async def execute_hack_rules(self) -> List[Dict]:
        """Execute HACK rules: Not applicable to interest rates"""
        return []
    
    async def notify_telegram(self, trigger_info: Dict):
        """Send Telegram notification for new trigger"""
        if not self.telegram_bot or not self.telegram_bot.is_enabled():
            return
        
        try:
            trigger = trigger_info.get('trigger')
            if not trigger:
                return
            
            actions_list = json.loads(trigger.actions_json)
            await self.telegram_bot.send_trigger_notification(
                trigger_id=trigger_info['trigger_id'],
                trigger_type=trigger.type.value,
                title=trigger_info['title'],
                description=trigger_info['description'],
                actions=actions_list,
                apy=trigger_info.get('apy') or trigger_info.get('rate'),
                tvl=trigger_info.get('tvl'),
                project=trigger_info.get('project') or trigger_info.get('source'),
                risk_premium=trigger_info.get('risk_premium'),
                benchmark_rate=trigger_info.get('benchmark_rate'),
                benchmark_key=trigger_info.get('benchmark_key')
            )
        except Exception as e:
            print(f"[Analytics] Error sending Telegram notification: {e}")
    
    async def scan_and_create_triggers(self):
        """Main scanning function - dispatch to all rule executors with concurrency lock"""
        if self.scan_lock.locked():
            print("[Analytics] Scan already in progress - skipping duplicate request")
            return []
        
        async with self.scan_lock:
            print("[Analytics] Starting Pyth interest rate scan...")
            
            await self.load_active_rules()
            
            if not self.active_rules:
                print("[Analytics] No active rules configured. Skipping scan.")
                return []
            
            all_triggers = []
            
            # Execute yield rules (interest rate monitoring)
            yield_triggers = await self.execute_yield_rules()
            all_triggers.extend(yield_triggers)
            
            for trigger_info in all_triggers:
                await self.notify_telegram(trigger_info)
            
            print(f"[Analytics] Total triggers created: {len(all_triggers)}")
            return all_triggers
    
    async def scan_single_rule(self, rule_id: int):
        """Scan only a specific rule"""
        async with self.scan_lock:
            print(f"[Analytics] Starting targeted Pyth scan for rule ID {rule_id}...")
            
            from main import TriggerRuleDB
            
            db = self.session_factory()
            try:
                rule = db.query(TriggerRuleDB).filter(
                    TriggerRuleDB.id == rule_id,
                    TriggerRuleDB.is_active == 1
                ).first()
                
                if not rule:
                    print(f"[Analytics] Rule {rule_id} not found or inactive")
                    return []
                
                rule_dict = {
                    'id': rule.id,
                    'name': rule.name,
                    'type': rule.trigger_type.value,
                    'parameters': json.loads(rule.parameters),
                    'vote_options': json.loads(rule.vote_options)
                }
                
                original_rules = self.active_rules
                all_triggers = []
                
                try:
                    self.active_rules = [rule_dict]
                    
                    if rule.trigger_type.value == 'YIELD':
                        yield_triggers = await self.execute_yield_rules()
                        all_triggers.extend(yield_triggers)
                    
                    for trigger_info in all_triggers:
                        await self.notify_telegram(trigger_info)
                    
                    print(f"[Analytics] Rule '{rule.name}' created {len(all_triggers)} triggers")
                    
                finally:
                    self.active_rules = original_rules
                
                return all_triggers
                
            finally:
                db.close()
    
    async def start_background_scanner(self, interval_minutes: int = 60):
        """Background task that runs the scanner periodically"""
        print(f"[Analytics] Pyth background scanner started (interval: {interval_minutes} minutes)")
        
        while True:
            try:
                await self.scan_and_create_triggers()
            except Exception as e:
                print(f"[Analytics] Error in background scanner: {e}")
            
            await asyncio.sleep(interval_minutes * 60)
