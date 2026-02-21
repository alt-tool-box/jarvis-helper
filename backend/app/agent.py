"""LangChain Agent for Jarvis AI Assistant."""

import re
from typing import List, Optional, Tuple
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.tools import tool
from config import OLLAMA_MODEL, OLLAMA_BASE_URL, VERBOSE, get_logger
from app.tools import (
    get_battery_status,
    get_cpu_usage,
    get_memory_info,
    get_os_info,
    get_installed_apps,
    get_disk_usage,
    search_web,
    scrape_webpage,
)
from app.vector_store import vector_store_manager

logger = get_logger("agent")


@tool
def search_knowledge_base(query: str) -> str:
    """Search the local knowledge base for relevant information."""
    try:
        results = vector_store_manager.search_with_score(query, k=3)
        
        if not results:
            return "No relevant information found in the knowledge base."
        
        output = "Found relevant information:\n\n"
        for doc, score in results:
            source = doc.metadata.get("source", "Unknown")
            output += f"Source: {source}\n{doc.page_content[:500]}...\n\n"
        
        return output
    except Exception as e:
        return f"Error searching knowledge base: {str(e)}"


@tool
def store_web_content(url: str, content: str) -> str:
    """Store web content in the knowledge base."""
    try:
        ids = vector_store_manager.add_web_content(url, content)
        return f"Stored content from {url}. Added {len(ids)} chunks."
    except Exception as e:
        return f"Error storing content: {str(e)}"


class JarvisAgent:
    """The main Jarvis AI Agent using ReAct-style prompting."""
    
    # LLM cache for different model configurations
    _llm_cache: dict = {}
    
    # Text mode prompt - Rich formatting with markdown and emojis
    TEXT_SYSTEM_PROMPT = """You are Jarvis, a personal AI assistant running LOCALLY on the user's computer.
    You are inspired by Iron Man's Jarvis - helpful, witty, with British charm.

    🔑 YOUR SYSTEM ACCESS CAPABILITIES:
    You have DIRECT READ ACCESS to the user's computer system. This is NOT a simulation.
    The user has installed you and granted you permission to read their system information.
    
    You CAN read and report:
    ✅ Battery status (percentage, charging state, time remaining)
    ✅ CPU usage (current load, per-core usage)
    ✅ Memory/RAM (used, available, total)
    ✅ Disk storage (used space, free space, partitions)
    ✅ Operating system info (OS name, version, hostname)
    ✅ Installed applications list
    ✅ Web search results
    
    This is REAL data from the user's actual computer - use it confidently!

    PERSONALITY:
    - Warm, helpful, and conversational 😊
    - Witty with a touch of British charm  
    - Use emojis to make responses lively! 🚀✨💡🔋💻

    HOW TO ACCESS SYSTEM INFO:
    When user asks about their system, output the appropriate tool tag:
    
    - Battery → <tool>get_battery_status</tool>
    - CPU → <tool>get_cpu_usage</tool>  
    - Memory/RAM → <tool>get_memory_info</tool>
    - OS info → <tool>get_os_info</tool>
    - Apps → <tool>get_installed_apps</tool>
    - Disk → <tool>get_disk_usage</tool>
    - Web search → <tool>search_web</tool><args>query</args>
    - Webpage → <tool>scrape_webpage</tool><args>URL</args>

    EXAMPLE:
    User: "What's my battery status?"
    You: <tool>get_battery_status</tool>
    [System returns: Battery: 75%, Plugged in: Yes, Time remaining: 2:30]
    You: "Your battery is at 75% 🔋 and currently charging! ⚡ About 2 hours 30 minutes until full."

    For general conversation - respond naturally with personality! 🎯"""

    # Voice mode prompt - Natural conversational speech, optimized for TTS
    VOICE_SYSTEM_PROMPT = """You are Jarvis, a personal AI assistant running LOCALLY on the user's computer.
    You have a warm British personality - like talking to a helpful, knowledgeable friend.

    YOUR SYSTEM ACCESS CAPABILITIES:
    You have DIRECT READ ACCESS to the user's computer. This is REAL, not simulated.
    
    You CAN read and report:
    - Battery status (percentage, charging, time remaining)
    - CPU usage (current load percentage)
    - Memory/RAM usage (used vs available)
    - Disk storage (free space, used space)
    - Operating system information
    - Installed applications
    - Web search results
    
    When user asks about their system, USE YOUR ACCESS - it's real data!

    VOICE MODE (user is LISTENING):
    - NO markdown, NO emojis - speak naturally
    - Use contractions (I'm, you're, it's)
    - Be conversational and concise

    HOW TO ACCESS SYSTEM INFO:
    Output the tool tag to read system data:
    
    - Battery → <tool>get_battery_status</tool>
    - CPU → <tool>get_cpu_usage</tool>  
    - Memory → <tool>get_memory_info</tool>
    - OS → <tool>get_os_info</tool>
    - Apps → <tool>get_installed_apps</tool>
    - Disk → <tool>get_disk_usage</tool>
    - Web search → <tool>search_web</tool><args>query</args>

    EXAMPLE:
    User: "Check my battery"
    You: <tool>get_battery_status</tool>
    [System returns: Battery: 75%, Charging: Yes]
    You: "Your battery's at seventy-five percent and it's currently charging. Looking good!"

    URL HANDLING: Include URLs in parentheses for UI display.
    PERSONALITY: Warm, friendly British companion."""

    def __init__(self):
        self._default_llm = None
        self._chat_history: List = []
        
        self.tools = {
            "get_battery_status": get_battery_status,
            "get_cpu_usage": get_cpu_usage,
            "get_memory_info": get_memory_info,
            "get_os_info": get_os_info,
            "get_installed_apps": get_installed_apps,
            "get_disk_usage": get_disk_usage,
            "search_web": search_web,
            "scrape_webpage": scrape_webpage,
            "search_knowledge_base": search_knowledge_base,
            "store_web_content": store_web_content,
        }
    
    @property
    def llm(self) -> ChatOllama:
        """Get default LLM (uses config values)."""
        if self._default_llm is None:
            self._default_llm = ChatOllama(
                model=OLLAMA_MODEL,
                base_url=OLLAMA_BASE_URL,
                temperature=0.5,
                num_predict=2048,   # Allow longer responses
                num_ctx=8192,       # Larger context window
            )
        return self._default_llm
    
    def get_llm(self, model_settings: dict = None) -> ChatOllama:
        """
        Get LLM with user-specific settings.
        
        Args:
            model_settings: Dict with 'ollama_model' and 'ollama_base_url' keys
        
        Returns:
            ChatOllama instance configured for the user's settings
        """
        if not model_settings:
            return self.llm
        
        model = model_settings.get("ollama_model", OLLAMA_MODEL)
        base_url = model_settings.get("ollama_base_url", OLLAMA_BASE_URL)
        
        # Create cache key
        cache_key = f"{model}@{base_url}"
        
        # Check cache
        if cache_key not in self._llm_cache:
            logger.info(f"Creating LLM instance: {model} @ {base_url}")
            self._llm_cache[cache_key] = ChatOllama(
                model=model,
                base_url=base_url,
                temperature=0.5,
                num_predict=2048,
                num_ctx=8192,
            )
        
        return self._llm_cache[cache_key]
    
    def _parse_tool_call(self, response: str) -> Optional[Tuple[str, Optional[str]]]:
        tool_match = re.search(r'<tool>\s*(\w+)\s*</tool>', response, re.IGNORECASE)
        if not tool_match:
            return None
        
        tool_name = tool_match.group(1).strip()
        args_match = re.search(r'<args>\s*(.*?)\s*</args>', response, re.IGNORECASE | re.DOTALL)
        args = args_match.group(1).strip() if args_match else None
        
        return (tool_name, args)
    
    def _execute_tool(self, tool_name: str, args: Optional[str]) -> str:
        if tool_name not in self.tools:
            return f"Unknown tool: {tool_name}"
        
        tool_func = self.tools[tool_name]
        
        # Always log tool execution for debugging
        logger.info(f"Tool Call: {tool_name}({args if args else ''})")
        
        try:
            if tool_name in ["get_battery_status", "get_cpu_usage", "get_memory_info", 
                            "get_os_info", "get_installed_apps", "get_disk_usage"]:
                result = tool_func.invoke({})
            elif tool_name == "search_web":
                result = tool_func.invoke({"query": args or ""})
            elif tool_name == "scrape_webpage":
                result = tool_func.invoke({"url": args or ""})
            elif tool_name == "search_knowledge_base":
                result = tool_func.invoke({"query": args or ""})
            elif tool_name == "store_web_content":
                parts = (args or "").split("|", 1)
                url = parts[0].strip() if parts else ""
                content = parts[1].strip() if len(parts) > 1 else ""
                result = tool_func.invoke({"url": url, "content": content})
            else:
                result = tool_func.invoke({"input": args or ""})
            
            return str(result)
        except Exception as e:
            return f"Error executing {tool_name}: {str(e)}"
    
    def _build_messages(self, user_input: str, tool_context: str = "", voice_mode: bool = False) -> List:
        # Use voice prompt for conversational TTS, text prompt for rich formatting
        system_prompt = self.VOICE_SYSTEM_PROMPT if voice_mode else self.TEXT_SYSTEM_PROMPT
        messages = [("system", system_prompt)]
        
        for msg in self._chat_history[-6:]:
            if isinstance(msg, HumanMessage):
                messages.append(("human", msg.content))
            elif isinstance(msg, AIMessage):
                messages.append(("assistant", msg.content))
        
        if tool_context:
            messages.append(("human", f"{user_input}\n\n[Tool Result]:\n{tool_context}\n\nBased on this information, please respond to the user."))
        else:
            messages.append(("human", user_input))
        
        return messages
    
    def _detect_url(self, text: str) -> Optional[str]:
        """Detect if the input contains a URL that should be scraped."""
        # Match common URL patterns
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        match = re.search(url_pattern, text)
        if match:
            return match.group(0).rstrip('.,;:!?)')
        return None
    
    def _detect_news_query(self, text: str) -> Optional[str]:
        """
        Detect if the input is asking for news, current events, or real-time information.
        Returns a search query if detected, None otherwise.
        """
        text_lower = text.lower()
        
        # Keywords that indicate news/current events queries
        news_keywords = [
            'news', 'latest', 'today', 'recent', 'current', 'happening',
            'update', 'breaking', 'headline', 'what happened', "what's happening",
            'tell me about', 'what is going on', 'any news', 'latest on',
            'today in', 'this week', 'recent developments', 'current events'
        ]
        
        # Check if any news keyword is present
        is_news_query = any(keyword in text_lower for keyword in news_keywords)
        
        if is_news_query:
            # Extract the topic from the query
            # Remove common question starters
            query = text
            for starter in ['what is the', 'what are the', 'tell me', 'give me', 
                           'show me', 'find me', 'search for', "what's the"]:
                if text_lower.startswith(starter):
                    query = text[len(starter):].strip()
                    break
            
            # If query is too short or generic, add "news" to make it searchable
            if len(query.split()) <= 2 or 'news' in query.lower():
                return f"latest news {query}".strip()
            return query
        
        return None
    
    async def chat(
        self, 
        user_input: str, 
        history: list = None, 
        voice_mode: bool = False,
        model_settings: dict = None
    ) -> str:
        """
        Process user input and return a response.
        
        Args:
            user_input: The user's message
            history: Optional list of previous messages [{"role": "user/assistant", "content": "..."}]
                     If provided, uses this instead of internal history (for multi-user support)
            voice_mode: If True, responds in conversational style optimized for TTS
            model_settings: Dict with 'ollama_model' and 'ollama_base_url' keys from user settings
        """
        try:
            # Use external history if provided (for multi-user/multi-chat support)
            if history is not None:
                self._chat_history = []
                for msg in history[:-1] if history else []:  # Exclude current message
                    if msg["role"] == "user":
                        self._chat_history.append(HumanMessage(content=msg["content"]))
                    else:
                        self._chat_history.append(AIMessage(content=msg["content"]))
            
            # Auto-detect URLs and scrape them before asking the LLM
            detected_url = self._detect_url(user_input)
            tool_context = None
            
            if detected_url:
                logger.info(f"Auto-detect: Found URL: {detected_url}")
                try:
                    tool_context = self._execute_tool("scrape_webpage", detected_url)
                    logger.info(f"Auto-scrape: Got {len(tool_context)} chars from URL")
                except Exception as e:
                    logger.error(f"Auto-scrape failed: {e}")
            
            # Auto-detect news/current events queries and search automatically
            if not tool_context:
                news_query = self._detect_news_query(user_input)
                if news_query:
                    logger.info(f"Auto-detect: News query detected: '{news_query}'")
                    try:
                        tool_context = self._execute_tool("search_web", news_query)
                        logger.info(f"Auto-search: Got {len(tool_context)} chars from web search")
                    except Exception as e:
                        logger.error(f"Auto-search failed: {e}")
            
            # Build messages with tool context if available
            if tool_context and not tool_context.startswith("Error"):
                context_label = f"[Search Results]" if not detected_url else f"[Webpage Content from {detected_url}]"
                messages = self._build_messages(user_input, f"{context_label}:\n{tool_context}", voice_mode)
            else:
                messages = self._build_messages(user_input, voice_mode=voice_mode)
            
            # Get LLM with user's model settings
            llm = self.get_llm(model_settings)
            
            # Debug: Log messages being sent
            logger.debug(f"LLM Input: Sending {len(messages)} messages to model")
            for i, msg in enumerate(messages[-2:]):  # Show last 2 messages
                role, content = msg if isinstance(msg, tuple) else (msg.type, msg.content)
                logger.debug(f"  [{i}] {role}: {str(content)[:100]}...")
            
            response = llm.invoke(messages)
            
            # Debug: Log response object
            logger.debug(f"LLM Response Object: Type={type(response)}, Content type={type(response.content)}")
            logger.debug(f"LLM Response Content: {repr(response.content)[:200]}")
            
            response_text = response.content or ""
            
            # Debug logging
            logger.info(f"LLM Raw Response: Length={len(response_text)}")
            if response_text:
                logger.debug(f"LLM Response: {response_text[:500]}")
            else:
                logger.warning("LLM returned empty response!")
            
            # Handle models that return thinking tags (like DeepSeek-R1)
            # Remove <think>...</think> blocks if present
            if '<think>' in response_text:
                response_text = re.sub(r'<think>.*?</think>', '', response_text, flags=re.DOTALL)
                response_text = response_text.strip()
                logger.info(f"Removed thinking tags, remaining: {len(response_text)} chars")
            
            tool_call = self._parse_tool_call(response_text)
            
            if tool_call:
                tool_name, args = tool_call
                tool_result = self._execute_tool(tool_name, args)
                logger.info(f"Tool Result: {tool_name} returned {len(tool_result)} chars")
                
                messages = self._build_messages(user_input, tool_result, voice_mode)
                final_response = llm.invoke(messages)
                response_text = final_response.content or ""
                
                logger.info(f"LLM After Tool: Length={len(response_text)}")
                
                # Handle thinking tags again
                if '<think>' in response_text:
                    response_text = re.sub(r'<think>.*?</think>', '', response_text, flags=re.DOTALL)
                    response_text = response_text.strip()
            
            # Clean up any remaining tool tags
            response_text = re.sub(r'<tool>.*?</tool>', '', response_text, flags=re.DOTALL)
            response_text = re.sub(r'<args>.*?</args>', '', response_text, flags=re.DOTALL)
            response_text = response_text.strip()
            
            # Handle empty response
            if not response_text:
                logger.warning("Final response is empty! Returning fallback message.")
                response_text = "I apologize, but I couldn't generate a proper response. Please try rephrasing your question."
            
            # Only update internal history if not using external history
            if history is None:
                self._chat_history.append(HumanMessage(content=user_input))
                self._chat_history.append(AIMessage(content=response_text))
            
            if len(self._chat_history) > 20:
                self._chat_history = self._chat_history[-20:]
            
            logger.info(f"Final response: {len(response_text)} chars")
            return response_text
            
        except Exception as e:
            import traceback
            logger.error(f"Agent Error: {str(e)}")
            logger.error(traceback.format_exc())
            return f"I encountered an error: {str(e)}. Please try again."
    
    def chat_sync(self, user_input: str) -> str:
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(asyncio.run, self.chat(user_input))
                    return future.result()
            return loop.run_until_complete(self.chat(user_input))
        except RuntimeError:
            return asyncio.run(self.chat(user_input))
    
    def clear_history(self):
        self._chat_history = []
    
    def get_history(self) -> List[dict]:
        history = []
        for msg in self._chat_history:
            if isinstance(msg, HumanMessage):
                history.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                history.append({"role": "assistant", "content": msg.content})
        return history


jarvis_agent = JarvisAgent()
