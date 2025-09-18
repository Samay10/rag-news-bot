const axios = require("axios");
const redisClient = require("../services/redisClient");

const RAG_SERVICE_URL = process.env.RAG_SERVICE_URL || "http://localhost:8000";
const CHAT_TTL = 3600; // 1 hour TTL

// Save message in Redis (per session)
async function saveMessage(sessionId, message) {
  try {
    const key = `chat:${sessionId}`;
    const messageWithTimestamp = {
      ...message,
      timestamp: message.timestamp || new Date().toISOString()
    };
    
    await redisClient.rPush(key, JSON.stringify(messageWithTimestamp));
    await redisClient.expire(key, CHAT_TTL);
    
    console.log(`Message saved for session ${sessionId}`);
  } catch (error) {
    console.error("Error saving message to Redis:", error);
    throw error;
  }
}

// Get session history
async function getHistory(sessionId) {
  try {
    const key = `chat:${sessionId}`;
    const msgs = await redisClient.lRange(key, 0, -1);
    return msgs.map((m) => JSON.parse(m));
  } catch (error) {
    console.error("Error getting history from Redis:", error);
    return [];
  }
}

// Clear session
async function clearSession(sessionId) {
  try {
    const key = `chat:${sessionId}`;
    await redisClient.del(key);
    console.log(`Session ${sessionId} cleared`);
    return true;
  } catch (error) {
    console.error("Error clearing session:", error);
    throw error;
  }
}

// Send message to RAG service
async function queryRag(sessionId, question, k = 5) {
  try {
    console.log(`Querying RAG service for session ${sessionId}: ${question}`);
    
    const response = await axios.post(`${RAG_SERVICE_URL}/query`, {
      session_id: sessionId,
      question: question,
      k: k,
    }, {
      timeout: 30000, // 30 second timeout
      headers: {
        'Content-Type': 'application/json'
      }
    });

    const { answer, sources, cached } = response.data;
    
    console.log(`RAG response received (cached: ${cached})`);
    
    return {
      answer: answer,
      sources: sources || [],
      cached: cached || false
    };
    
  } catch (error) {
    console.error("Error calling RAG service:", error.message);
    
    if (error.code === 'ECONNREFUSED') {
      return {
        answer: "RAG service is currently unavailable. Please try again later.",
        sources: [],
        cached: false,
        error: true
      };
    }
    
    if (error.response) {
      console.error("RAG service error response:", error.response.data);
      return {
        answer: `Error from RAG service: ${error.response.data.detail || 'Unknown error'}`,
        sources: [],
        cached: false,
        error: true
      };
    }
    
    return {
      answer: "Sorry, I couldn't get an answer at the moment. Please try again.",
      sources: [],
      cached: false,
      error: true
    };
  }
}

// Get chat history from RAG service
async function getChatHistory(sessionId) {
  try {
    const response = await axios.get(`${RAG_SERVICE_URL}/history/${sessionId}`, {
      timeout: 10000
    });
    return response.data;
  } catch (error) {
    console.error("Error getting chat history from RAG service:", error.message);
    // Fallback to local Redis
    const messages = await getHistory(sessionId);
    return {
      session_id: sessionId,
      messages: messages
    };
  }
}

// Clear chat history via RAG service
async function clearChatHistory(sessionId) {
  try {
    await axios.delete(`${RAG_SERVICE_URL}/clear/${sessionId}`, {
      timeout: 10000
    });
    // Also clear local cache
    await clearSession(sessionId);
    return true;
  } catch (error) {
    console.error("Error clearing chat history via RAG service:", error.message);
    // Fallback to local clear
    return await clearSession(sessionId);
  }
}

// Health check for RAG service
async function checkRagServiceHealth() {
  try {
    const response = await axios.get(`${RAG_SERVICE_URL}/health`, {
      timeout: 5000
    });
    return response.data;
  } catch (error) {
    console.error("RAG service health check failed:", error.message);
    return {
      status: "unhealthy",
      error: error.message
    };
  }
}

module.exports = {
  saveMessage,
  getHistory,
  clearSession,
  queryRag,
  getChatHistory,
  clearChatHistory,
  checkRagServiceHealth,
};