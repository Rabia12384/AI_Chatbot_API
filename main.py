from fastapi import FastAPI,Depends
from fastapi.middleware.cors import  CORSMiddleware
from sqlalchemy  import String,Integer,Column,Text,DateTime
from sqlalchemy.sql import func
from database import Base,engine,get_db
from pydantic import BaseModel 
from sqlalchemy.orm import Session
from openai  import OpenAI
from typing import List



client=OpenAI()
app=FastAPI(title="AI Chatbot API")



app.add_middleware(
    CORSMiddleware,#CORS controls which frontend websites are allowed to send apis request to our backend
    allow_origins=["*"],# this allow all websites to access this api
    allow_methods=["*"],#this allow all methods to access this api
    allow_headers=["*"],# this allow frontend to send any header
)


class MessageCreate(BaseModel):#pydantic model  to validate  the request body
    role:str                 # this class explain what user will send
    content:str
class MessageResponse(MessageCreate):# this class explain what api will return
    id:int
    role:str
    content:str
    class Config:# meaning rhis pydantic model can read data from sqlalchemy orm objects even though they are not dict
        orm_mode=True
 
 
class Message(Base):# this is model  to create tablein database
    __tablename__="messages"
    id=Column(Integer,primary_key=True,index=True)#index makes the queries faster
    role=Column(String,index=True)#this column storeswhosent the message,"user or assistant"
    content=Column(Text)#this column stores the actual message
    timestamp=Column(DateTime(timezone=True),server_default=func.now())# this column stores when the message was sent


Base.metadata.create_all(bind=engine) #this line  converts our define model a into table and  store them in database


# writing crud code 
def save_message(db:Session,msg:MessageCreate):
    """save user or assistant message to database"""
    new_msg=Message(role=msg.role,content=msg.content)
    db.add(new_msg)
    db.commit()
    db.refresh(new_msg)
    return new_msg
def get_all_messages(db:Session):
    """return all messages from database"""
    return db.query(Message).order_by(Message.timestamp).all()


@app.post("/chat/",response_model=MessageResponse)
async def chat(msg:MessageCreate,db:Session=Depends(get_db)):
    user_msg=save_message(db,msg)#save user message to database
    try:
        # Call OpenAI API
        response = client.chat.completions.create(
            model="gpt-40-mini",
            messages=[{"role": "user", "content": msg.content}]
        )
        reply_text = response.choices[0].message["content"]

        # Save bot message
        bot_msg = save_message(db, MessageCreate(role="assistant", content=reply_text))
        return bot_msg

    except Exception as e:
        # Handle any OpenAI-related errors
        return {
            "id": user_msg.id,
            "role": "assistant",
            "content": f"⚠️ OpenAI API error: {str(e)}"
        }   


@app.get("/messages/",response_model=List[MessageResponse])  
def get_messages(db:Session=Depends(get_db)):
    """Return full chat history"""
    return get_all_messages(db)
