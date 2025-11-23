import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime, timedelta
from typing import Optional
import json

class TriggerScheduler:
    def __init__(self, db_session_factory, analytics_engine, telegram_bot, wallet_service):
        self.db_factory = db_session_factory
        self.analytics = analytics_engine
        self.telegram = telegram_bot
        self.wallet = wallet_service
        self.scheduler = AsyncIOScheduler()
        
    async def start(self):
        """Start the scheduler"""
        print("[Scheduler] Starting autonomous execution loop...")
        
        self.scheduler.add_job(
            self.lifecycle_loop,
            'interval',
            seconds=60,
            id='lifecycle_loop',
            replace_existing=True
        )
        
        self.scheduler.start()
        print("[Scheduler] Lifecycle loop started (runs every 60 seconds)")
    
    async def lifecycle_loop(self):
        """Main control loop - runs all 3 phases"""
        print(f"\n[Scheduler] ===== Lifecycle Loop: {datetime.now().strftime('%H:%M:%S')} =====")
        
        try:
            await self.phase_a_detection()
            await self.phase_b_resolution()
            await self.phase_c_execution()
        except Exception as e:
            print(f"[Scheduler] Error in lifecycle loop: {e}")
    
    async def phase_a_detection(self):
        """
        Phase A: Detection (Pending -> Voting)
        - Run analytics to find new triggers
        - Create triggers with PENDING status
        - Send Telegram voting message
        - Update status to VOTING
        """
        print("[Scheduler] Phase A: Detection")
        
        from main import TriggerDB, TriggerStatusEnum
        
        db = self.db_factory()
        try:
            pending_triggers = db.query(TriggerDB).filter(
                TriggerDB.status == TriggerStatusEnum.PENDING
            ).all()
            
            if not pending_triggers:
                print("[Scheduler] No pending triggers found")
                return
            
            for trigger in pending_triggers:
                print(f"[Scheduler] Processing pending trigger: {trigger.id}")
                
                try:
                    actions = json.loads(trigger.actions_json)
                    
                    if self.telegram and self.telegram.is_enabled():
                        message_id = await self.telegram.send_trigger_notification(
                            trigger_id=trigger.id,
                            trigger_type=trigger.type.value,
                            title=trigger.title,
                            description=trigger.description,
                            actions=actions
                        )
                        
                        trigger.poll_message_id = str(message_id) if message_id else None
                    
                    trigger.status = TriggerStatusEnum.VOTING
                    trigger.expires_at = datetime.utcnow() + timedelta(minutes=5)
                    
                    db.commit()
                    print(f"[Scheduler] Trigger {trigger.id} moved to VOTING (expires in 5 min)")
                    
                except Exception as e:
                    print(f"[Scheduler] Error processing trigger {trigger.id}: {e}")
                    db.rollback()
        finally:
            db.close()
    
    async def phase_b_resolution(self):
        """
        Phase B: Resolution (Voting -> Executing)
        - Find voting triggers ready for resolution:
          1. Triggers past expiration time OR
          2. Triggers where all eligible voters have voted (early execution)
        - Tally votes and determine winner
        - Update status to EXECUTING
        - Notify via Telegram
        """
        print("[Scheduler] Phase B: Resolution")
        
        from main import TriggerDB, VoteDB, UserDB, TriggerStatusEnum
        
        db = self.db_factory()
        try:
            # Get all voting triggers
            voting_triggers = db.query(TriggerDB).filter(
                TriggerDB.status == TriggerStatusEnum.VOTING
            ).all()
            
            if not voting_triggers:
                print("[Scheduler] No voting triggers")
                return
            
            # Count total eligible voters (registered users)
            total_voters = db.query(UserDB).count()
            print(f"[Scheduler] Total eligible voters: {total_voters}")
            
            # Filter triggers ready for resolution
            ready_for_resolution = []
            for trigger in voting_triggers:
                is_expired = trigger.expires_at <= datetime.utcnow()
                votes_count = db.query(VoteDB).filter(VoteDB.trigger_id == trigger.id).count()
                all_votes_in = (total_voters > 0 and votes_count >= total_voters)
                
                if is_expired:
                    print(f"[Scheduler] Trigger {trigger.id} expired - resolving")
                    ready_for_resolution.append(trigger)
                elif all_votes_in:
                    print(f"[Scheduler] Trigger {trigger.id} has all votes ({votes_count}/{total_voters}) - early resolution")
                    ready_for_resolution.append(trigger)
                else:
                    print(f"[Scheduler] Trigger {trigger.id} waiting for votes ({votes_count}/{total_voters})")
            
            if not ready_for_resolution:
                print("[Scheduler] No triggers ready for resolution")
                return
            
            expired_voting = ready_for_resolution
            
            for trigger in expired_voting:
                print(f"[Scheduler] Tallying votes for trigger: {trigger.id}")
                
                try:
                    votes = db.query(VoteDB).filter(VoteDB.trigger_id == trigger.id).all()
                    
                    vote_counts = {}
                    for vote in votes:
                        vote_counts[vote.choice_id] = vote_counts.get(vote.choice_id, 0) + vote.weight
                    
                    if vote_counts:
                        winning_action_id = max(vote_counts, key=vote_counts.get)
                        winning_count = vote_counts[winning_action_id]
                        
                        actions = json.loads(trigger.actions_json)
                        winning_action = next((a for a in actions if a['id'] == winning_action_id), None)
                        
                        trigger.winning_action = winning_action_id
                        trigger.status = TriggerStatusEnum.EXECUTING
                        
                        db.commit()
                        
                        print(f"[Scheduler] Winner: {winning_action['description'] if winning_action else winning_action_id} ({winning_count} votes)")
                        
                        if self.telegram and self.telegram.is_enabled():
                            await self.telegram.send_message(
                                f"🗳️ Voting Closed for {trigger.title}\n\n"
                                f"Winner: {winning_action['description'] if winning_action else winning_action_id}\n"
                                f"Votes: {winning_count}/{len(votes)}\n\n"
                                f"⚙️ Executing action..."
                            )
                    else:
                        print(f"[Scheduler] No votes for trigger {trigger.id}, marking as EXPIRED")
                        trigger.status = TriggerStatusEnum.EXPIRED
                        db.commit()
                        
                except Exception as e:
                    print(f"[Scheduler] Error resolving trigger {trigger.id}: {e}")
                    db.rollback()
        finally:
            db.close()
    
    async def phase_c_execution(self):
        """
        Phase C: Execution (Executing -> Completed/Failed)
        - Find triggers in EXECUTING status
        - Call wallet service to execute action
        - Update status based on result
        - Notify via Telegram with tx hash
        """
        print("[Scheduler] Phase C: Execution")
        
        from main import TriggerDB, TriggerStatusEnum
        
        db = self.db_factory()
        try:
            executing_triggers = db.query(TriggerDB).filter(
                TriggerDB.status == TriggerStatusEnum.EXECUTING
            ).all()
            
            if not executing_triggers:
                print("[Scheduler] No triggers awaiting execution")
                return
            
            for trigger in executing_triggers:
                print(f"[Scheduler] Executing trigger: {trigger.id}")
                
                try:
                    actions = json.loads(trigger.actions_json)
                    winning_action = next((a for a in actions if a['id'] == trigger.winning_action), None)
                    
                    if not winning_action:
                        print(f"[Scheduler] Winning action not found for trigger {trigger.id}")
                        trigger.status = TriggerStatusEnum.FAILED
                        db.commit()
                        continue
                    
                    action_type = winning_action.get('type', 'unknown')
                    params = winning_action.get('params', {})
                    
                    print(f"[Scheduler] Calling wallet.execute_action({action_type}, {params})")
                    tx_hash = await self.wallet.execute_action(action_type, params)
                    
                    if tx_hash:
                        trigger.execution_tx_hash = tx_hash
                        trigger.status = TriggerStatusEnum.COMPLETED
                        
                        db.commit()
                        
                        print(f"[Scheduler] Execution SUCCESS: {tx_hash}")
                        
                        if self.telegram and self.telegram.is_enabled():
                            # Check if this is a simulated or real transaction
                            if tx_hash.startswith("0xsimulated_") or tx_hash.startswith("0xstub_"):
                                # Simulation mode - no wallet configured
                                await self.telegram.send_message(
                                    f"✅ Action Approved (Simulation Mode)\n\n"
                                    f"Trigger: {trigger.title}\n"
                                    f"Action: {winning_action['description']}\n\n"
                                    f"⚠️ Running in simulation mode. Configure PRIVATE_KEY environment variable to enable real blockchain transactions."
                                )
                            else:
                                # Real transaction - show Arbiscan link
                                explorer_url = f"https://arbiscan.io/tx/{tx_hash}"
                                await self.telegram.send_message(
                                    f"✅ Execution Confirmed!\n\n"
                                    f"Trigger: {trigger.title}\n"
                                    f"Action: {winning_action['description']}\n"
                                    f"TX: {explorer_url}"
                                )
                    else:
                        print(f"[Scheduler] Execution FAILED for trigger {trigger.id}")
                        trigger.status = TriggerStatusEnum.FAILED
                        db.commit()
                        
                        if self.telegram and self.telegram.is_enabled():
                            await self.telegram.send_message(
                                f"❌ Execution Failed\n\n"
                                f"Trigger: {trigger.title}\n"
                                f"Action: {winning_action['description']}\n"
                                f"Reason: Transaction failed or wallet error"
                            )
                    
                except Exception as e:
                    print(f"[Scheduler] Error executing trigger {trigger.id}: {e}")
                    trigger.status = TriggerStatusEnum.FAILED
                    db.rollback()
                    db.commit()
        finally:
            db.close()
    
    def stop(self):
        """Stop the scheduler"""
        if self.scheduler.running:
            self.scheduler.shutdown()
            print("[Scheduler] Stopped")
