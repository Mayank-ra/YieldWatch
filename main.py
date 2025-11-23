from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, model_validator
from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, ForeignKey, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from contextlib import asynccontextmanager
import enum
import json
import asyncio
import os

@asynccontextmanager
async def lifespan(app: FastAPI):
    from server.analytics import PythAnalytics
    from server.telegram_bot import DeFiTelegramBot
    from server.wallet import WalletService
    from server.scheduler import TriggerScheduler
    
    telegram_bot = DeFiTelegramBot(SessionLocal)
    analytics = PythAnalytics(SessionLocal, telegram_bot=telegram_bot)
    wallet = WalletService()
    scheduler = TriggerScheduler(SessionLocal, analytics, telegram_bot, wallet)
    
    scanner_task = asyncio.create_task(analytics.start_background_scanner(interval_minutes=60))
    
    bot_task = None
    if telegram_bot.is_enabled():
        print("[Startup] Telegram bot token found - starting bot")
        bot_task = asyncio.create_task(telegram_bot.start_bot())
    else:
        print("[Startup] No Telegram bot token - bot disabled")
    
    await scheduler.start()
    
    app.state.telegram_bot = telegram_bot
    app.state.scheduler = scheduler
    app.state.wallet = wallet
    app.state.analytics = analytics
    
    yield
    
    scanner_task.cancel()
    if bot_task:
        await telegram_bot.stop_bot()
        bot_task.cancel()
    
    scheduler.stop()
    
    try:
        await scanner_task
        if bot_task:
            await bot_task
    except asyncio.CancelledError:
        print("[Shutdown] Background tasks stopped")

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SQLALCHEMY_DATABASE_URL = "sqlite:///./defi_triggers.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class TriggerTypeEnum(str, enum.Enum):
    RISK = "RISK"
    OPPORTUNITY = "OPPORTUNITY"
    HEALTH = "HEALTH"

class TriggerStatusEnum(str, enum.Enum):
    PENDING = "PENDING"
    VOTING = "VOTING"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"

class RuleTypeEnum(str, enum.Enum):
    YIELD = "YIELD"
    RISK_TVL = "RISK_TVL"
    LIQUIDATION = "LIQUIDATION"
    PEG = "PEG"
    HACK = "HACK"

class UserDB(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    telegram_user_id = Column(String, unique=True, nullable=False)
    telegram_chat_id = Column(String, nullable=False)
    telegram_username = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class TriggerDB(Base):
    __tablename__ = "triggers"
    
    id = Column(String, primary_key=True)
    type = Column(SQLEnum(TriggerTypeEnum), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    status = Column(SQLEnum(TriggerStatusEnum), default=TriggerStatusEnum.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)
    actions_json = Column(Text, nullable=False)
    pool_id = Column(String, nullable=True, index=True)
    poll_message_id = Column(String, nullable=True)
    winning_action = Column(String, nullable=True)
    execution_tx_hash = Column(String, nullable=True)
    
    votes = relationship("VoteDB", back_populates="trigger", cascade="all, delete-orphan")

class VoteDB(Base):
    __tablename__ = "votes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    trigger_id = Column(String, ForeignKey("triggers.id"), nullable=False)
    user_id = Column(String, nullable=False)
    choice_id = Column(String, nullable=False)
    weight = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    trigger = relationship("TriggerDB", back_populates="votes")

class TriggerRuleDB(Base):
    __tablename__ = "trigger_rules"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False)
    trigger_type = Column(SQLEnum(RuleTypeEnum), nullable=False)
    parameters = Column(Text, nullable=False)
    vote_options = Column(Text, nullable=False)
    is_active = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(bind=engine)

class ActionModel(BaseModel):
    id: str
    description: str
    type: str

class VoteModel(BaseModel):
    choiceId: str
    count: int
    percentage: int

class TriggerResponse(BaseModel):
    id: str
    type: str
    title: str
    description: str
    status: str
    createdAt: str
    expiresAt: str
    actions: List[ActionModel]
    votes: List[VoteModel]
    totalVotes: int

class CreateTriggerRequest(BaseModel):
    type: TriggerTypeEnum
    title: str
    description: str
    actions: List[ActionModel]
    expiresInMinutes: Optional[int] = 15

class CreateVoteRequest(BaseModel):
    triggerId: str
    userId: str
    choiceId: str
    weight: Optional[int] = 1

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def calculate_votes(trigger: TriggerDB) -> tuple[List[VoteModel], int]:
    actions = json.loads(trigger.actions_json)
    action_ids = [action["id"] for action in actions]
    
    vote_counts = {}
    for action_id in action_ids:
        vote_counts[action_id] = 0
    
    for vote in trigger.votes:
        if vote.choice_id in vote_counts:
            vote_counts[vote.choice_id] += vote.weight
    
    total_votes = sum(vote_counts.values())
    
    vote_models = []
    for action_id, count in vote_counts.items():
        percentage = int((count / total_votes * 100)) if total_votes > 0 else 0
        vote_models.append(VoteModel(choiceId=action_id, count=count, percentage=percentage))
    
    return vote_models, total_votes

def trigger_to_response(trigger: TriggerDB) -> TriggerResponse:
    actions = json.loads(trigger.actions_json)
    votes, total_votes = calculate_votes(trigger)
    
    return TriggerResponse(
        id=trigger.id,
        type=trigger.type.value,
        title=trigger.title,
        description=trigger.description,
        status=trigger.status.value,
        createdAt=trigger.created_at.isoformat(),
        expiresAt=trigger.expires_at.isoformat(),
        actions=[ActionModel(**action) for action in actions],
        votes=votes,
        totalVotes=total_votes
    )

@app.get("/api/triggers", response_model=List[TriggerResponse])
def get_triggers():
    db = next(get_db())
    try:
        triggers = db.query(TriggerDB).all()
        return [trigger_to_response(trigger) for trigger in triggers]
    finally:
        db.close()

@app.post("/api/webhook/trigger", response_model=TriggerResponse)
def create_trigger(request: CreateTriggerRequest):
    db = next(get_db())
    try:
        trigger_count = db.query(TriggerDB).count()
        trigger_id = f"trig-{str(trigger_count + 1).zfill(3)}"
        
        expires_at = datetime.utcnow() + timedelta(minutes=request.expiresInMinutes)
        
        actions_json = json.dumps([action.model_dump() for action in request.actions])
        
        new_trigger = TriggerDB(
            id=trigger_id,
            type=request.type,
            title=request.title,
            description=request.description,
            status=TriggerStatusEnum.PENDING,
            expires_at=expires_at,
            actions_json=actions_json
        )
        
        db.add(new_trigger)
        db.commit()
        db.refresh(new_trigger)
        
        return trigger_to_response(new_trigger)
    finally:
        db.close()

@app.post("/api/webhook/vote")
def create_vote(request: CreateVoteRequest):
    db = next(get_db())
    try:
        trigger = db.query(TriggerDB).filter(TriggerDB.id == request.triggerId).first()
        if not trigger:
            raise HTTPException(status_code=404, detail="Trigger not found")
        
        if trigger.status not in [TriggerStatusEnum.PENDING, TriggerStatusEnum.VOTING]:
            raise HTTPException(status_code=400, detail="Voting is closed for this trigger")
        
        actions = json.loads(trigger.actions_json)
        action_ids = [action["id"] for action in actions]
        if request.choiceId not in action_ids:
            raise HTTPException(status_code=400, detail="Invalid choice ID")
        
        existing_vote = db.query(VoteDB).filter(
            VoteDB.trigger_id == request.triggerId,
            VoteDB.user_id == request.userId
        ).first()
        
        if existing_vote:
            raise HTTPException(status_code=400, detail="User has already voted on this trigger")
        
        new_vote = VoteDB(
            trigger_id=request.triggerId,
            user_id=request.userId,
            choice_id=request.choiceId,
            weight=request.weight
        )
        
        db.add(new_vote)
        db.commit()
        
        return {"success": True, "message": "Vote recorded"}
    finally:
        db.close()

@app.get("/api/health")
def health_check():
    return {"status": "online", "service": "DeFi Trigger Bot API"}

class YieldRuleParameters(BaseModel):
    min_apy: Optional[float] = None
    min_risk_premium: Optional[float] = None
    benchmark_rate: Optional[str] = 'US10Y'
    chain: Optional[str] = None
    token: Optional[str] = None
    min_tvl: Optional[float] = 1000000
    
    @model_validator(mode='after')
    def validate_filtering_mode(self) -> 'YieldRuleParameters':
        if self.min_apy is None and self.min_risk_premium is None:
            raise ValueError('Either min_apy or min_risk_premium must be specified')
        return self

class RiskTVLRuleParameters(BaseModel):
    protocol_slug: str
    max_tvl_drop_percent: float

class LiquidationRuleParameters(BaseModel):
    protocol: str
    health_factor_threshold: float

class PegRuleParameters(BaseModel):
    token_address: str
    threshold_price: float

class HackRuleParameters(BaseModel):
    pass

class CreateTriggerRuleRequest(BaseModel):
    name: str
    trigger_type: RuleTypeEnum
    parameters: dict
    vote_options: List[str]
    is_active: Optional[bool] = True

class TriggerRuleResponse(BaseModel):
    id: int
    name: str
    trigger_type: str
    parameters: dict
    vote_options: List[str]
    is_active: bool
    created_at: str

@app.get("/api/rules", response_model=List[TriggerRuleResponse])
def get_trigger_rules():
    db = next(get_db())
    try:
        rules = db.query(TriggerRuleDB).all()
        
        return [
            TriggerRuleResponse(
                id=rule.id,
                name=rule.name,
                trigger_type=rule.trigger_type.value,
                parameters=json.loads(rule.parameters),
                vote_options=json.loads(rule.vote_options),
                is_active=bool(rule.is_active),
                created_at=rule.created_at.isoformat()
            )
            for rule in rules
        ]
    finally:
        db.close()

@app.post("/api/rules", response_model=TriggerRuleResponse)
async def create_trigger_rule(
    rule_request: CreateTriggerRuleRequest, 
    background_tasks: BackgroundTasks,
    request: Request
):
    db = next(get_db())
    try:
        # Validate parameters based on trigger type
        if rule_request.trigger_type == RuleTypeEnum.YIELD:
            YieldRuleParameters(**rule_request.parameters)
        elif rule_request.trigger_type == RuleTypeEnum.RISK_TVL:
            RiskTVLRuleParameters(**rule_request.parameters)
        elif rule_request.trigger_type == RuleTypeEnum.LIQUIDATION:
            LiquidationRuleParameters(**rule_request.parameters)
        elif rule_request.trigger_type == RuleTypeEnum.PEG:
            PegRuleParameters(**rule_request.parameters)
        elif rule_request.trigger_type == RuleTypeEnum.HACK:
            HackRuleParameters(**rule_request.parameters)
        
        new_rule = TriggerRuleDB(
            name=rule_request.name,
            trigger_type=rule_request.trigger_type,
            parameters=json.dumps(rule_request.parameters),
            vote_options=json.dumps(rule_request.vote_options),
            is_active=1 if rule_request.is_active else 0
        )
        
        db.add(new_rule)
        db.commit()
        db.refresh(new_rule)
        
        # Trigger immediate targeted scan for the new rule only
        print(f"[API] Rule created: {new_rule.name} (ID: {new_rule.id}) - triggering targeted scan")
        analytics = request.app.state.analytics
        background_tasks.add_task(analytics.scan_single_rule, new_rule.id)
        
        return TriggerRuleResponse(
            id=new_rule.id,
            name=new_rule.name,
            trigger_type=new_rule.trigger_type.value,
            parameters=json.loads(new_rule.parameters),
            vote_options=json.loads(new_rule.vote_options),
            is_active=bool(new_rule.is_active),
            created_at=new_rule.created_at.isoformat()
        )
    finally:
        db.close()

@app.delete("/api/rules/{rule_id}")
def delete_trigger_rule(rule_id: int):
    db = next(get_db())
    try:
        rule = db.query(TriggerRuleDB).filter(TriggerRuleDB.id == rule_id).first()
        if not rule:
            raise HTTPException(status_code=404, detail="Rule not found")
        
        db.delete(rule)
        db.commit()
        
        return {"success": True, "message": "Rule deleted successfully"}
    finally:
        db.close()

class RegisterTelegramUserRequest(BaseModel):
    telegram_user_id: str
    telegram_chat_id: str
    telegram_username: Optional[str] = None

@app.post("/api/telegram/register")
async def register_telegram_user(request: RegisterTelegramUserRequest):
    db = next(get_db())
    try:
        existing_user = db.query(UserDB).filter(
            UserDB.telegram_user_id == request.telegram_user_id
        ).first()
        
        if existing_user:
            return {"success": True, "message": "User already registered", "user_id": existing_user.id}
        
        new_user = UserDB(
            telegram_user_id=request.telegram_user_id,
            telegram_chat_id=request.telegram_chat_id,
            telegram_username=request.telegram_username
        )
        
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        return {"success": True, "message": "User registered successfully", "user_id": new_user.id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Registration failed: {str(e)}")
    finally:
        db.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
