const express = require("express");
const router = express.Router();
const chatController = require("../controllers/chatController");

// Get chat history for a session
router.get("/history/:sessionId", async (req, res) => {
  try {
    const { sessionId } = req.params;
    const history = await chatController.getChatHistory(sessionId);
    res.json(history);
  } catch (error) {
    console.error("Error getting chat history:", error);
    res.status(500).json({ 
      error: "Failed to get chat history",
      details: error.message 
    });
  }
});

// Clear chat history for a session
router.delete("/clear/:sessionId", async (req, res) => {
  try {
    const { sessionId } = req.params;
    await chatController.clearChatHistory(sessionId);
    res.json({ 
      status: "success", 
      message: `Chat history cleared for session ${sessionId}` 
    });
  } catch (error) {
    console.error("Error clearing chat history:", error);
    res.status(500).json({ 
      error: "Failed to clear chat history",
      details: error.message 
    });
  }
});

// Send a message (REST endpoint, alternative to WebSocket)
router.post("/message", async (req, res) => {
  try {
    const { sessionId, question, k } = req.body;
    
    if (!sessionId || !question) {
      return res.status(400).json({ 
        error: "Missing required fields: sessionId and question" 
      });
    }

    // Save user message
    const userMessage = {
      user: "me",
      text: question,
      timestamp: new Date().toISOString()
    };
    await chatController.saveMessage(sessionId, userMessage);

    // Get RAG response
    const ragResponse = await chatController.queryRag(sessionId, question, k);
    
    // Save bot message
    const botMessage = {
      user: "bot",
      text: ragResponse.answer,
      timestamp: new Date().toISOString(),
      sources: ragResponse.sources,
      cached: ragResponse.cached
    };
    await chatController.saveMessage(sessionId, botMessage);

    res.json({
      session_id: sessionId,
      user_message: userMessage,
      bot_response: botMessage,
      cached: ragResponse.cached
    });

  } catch (error) {
    console.error("Error processing message:", error);
    res.status(500).json({ 
      error: "Failed to process message",
      details: error.message 
    });
  }
});

// Health check endpoint
router.get("/health", async (req, res) => {
  try {
    const ragHealth = await chatController.checkRagServiceHealth();
    res.json({
      status: "healthy",
      timestamp: new Date().toISOString(),
      services: {
        chat_service: "healthy",
        rag_service: ragHealth.status
      }
    });
  } catch (error) {
    res.status(500).json({
      status: "unhealthy",
      error: error.message,
      timestamp: new Date().toISOString()
    });
  }
});

module.exports = router;