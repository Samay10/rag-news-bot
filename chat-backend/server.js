require("dotenv").config();
const express = require("express");
const http = require("http");
const { Server } = require("socket.io");
const cors = require("cors");

const chatRoutes = require("./routes/chat");
const chatController = require("./controllers/chatController");

const app = express();
const server = http.createServer(app);

// Configure CORS for both Express and Socket.IO
const corsOptions = {
  origin: process.env.FRONTEND_URL || "http://localhost:3000",
  credentials: true
};

const io = new Server(server, { 
  cors: corsOptions,
  transports: ['websocket', 'polling']
});

// Middleware
app.use(cors(corsOptions));
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true }));

// Request logging middleware
app.use((req, res, next) => {
  console.log(`${new Date().toISOString()} - ${req.method} ${req.path}`);
  next();
});

// Routes
app.use("/chat", chatRoutes);

// Health check
app.get("/", (req, res) => {
  res.json({
    message: "Chat backend is running",
    timestamp: new Date().toISOString(),
    version: "1.0.0"
  });
});

// Global health check
app.get("/health", async (req, res) => {
  try {
    const ragHealth = await chatController.checkRagServiceHealth();
    res.json({
      status: "healthy",
      timestamp: new Date().toISOString(),
      services: {
        chat_service: "healthy",
        rag_service: ragHealth.status,
        websocket: "healthy"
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

// WebSocket handling
io.on("connection", (socket) => {
  console.log(`User connected: ${socket.id}`);

  // Join a session room
  socket.on("joinSession", (sessionId) => {
    if (!sessionId) {
      socket.emit("error", { message: "Session ID is required" });
      return;
    }
    
    socket.join(sessionId);
    console.log(`User ${socket.id} joined session ${sessionId}`);
    
    // Send confirmation
    socket.emit("sessionJoined", { sessionId });
  });

  // Handle incoming messages
  socket.on("message", async ({ sessionId, user, text, k }) => {
    try {
      // Validate input
      if (!sessionId || !user || !text) {
        socket.emit("error", { 
          message: "Missing required fields: sessionId, user, and text" 
        });
        return;
      }

      const timestamp = new Date().toISOString();
      const userMsg = { user, text, timestamp };

      // Save user message in Redis
      await chatController.saveMessage(sessionId, userMsg);
      
      // Emit user message to all clients in the session
      io.to(sessionId).emit("message", userMsg);

      // Call Python RAG service only if user is "me"
      if (user === "me") {
        // Show typing indicator
        io.to(sessionId).emit("typing", { user: "bot", typing: true });

        try {
          const ragResponse = await chatController.queryRag(sessionId, text, k);
          
          const botMsg = {
            user: "bot",
            text: ragResponse.answer,
            timestamp: new Date().toISOString(),
            sources: ragResponse.sources,
            cached: ragResponse.cached
          };

          // Stop typing indicator
          io.to(sessionId).emit("typing", { user: "bot", typing: false });
          
          // Emit bot response
          io.to(sessionId).emit("message", botMsg);
          
          // If response was cached, emit cache status
          if (ragResponse.cached) {
            io.to(sessionId).emit("cacheHit", { 
              message: "Response served from cache",
              sessionId 
            });
          }

        } catch (ragError) {
          console.error("RAG service error:", ragError);
          
          // Stop typing indicator
          io.to(sessionId).emit("typing", { user: "bot", typing: false });
          
          const errorMsg = {
            user: "bot",
            text: "I'm experiencing technical difficulties. Please try again in a moment.",
            timestamp: new Date().toISOString(),
            error: true
          };
          
          io.to(sessionId).emit("message", errorMsg);
        }
      }

    } catch (error) {
      console.error("Error handling message:", error);
      
      io.to(sessionId).emit("error", {
        message: "Error processing your message. Please try again.",
        timestamp: new Date().toISOString()
      });
    }
  });

  // Handle history request
  socket.on("getHistory", async (sessionId) => {
    try {
      if (!sessionId) {
        socket.emit("error", { message: "Session ID is required" });
        return;
      }

      const history = await chatController.getChatHistory(sessionId);
      socket.emit("history", history);
      
    } catch (error) {
      console.error("Error getting history:", error);
      socket.emit("error", { 
        message: "Failed to load chat history" 
      });
    }
  });

  // Handle clear history request
  socket.on("clearHistory", async (sessionId) => {
    try {
      if (!sessionId) {
        socket.emit("error", { message: "Session ID is required" });
        return;
      }

      await chatController.clearChatHistory(sessionId);
      
      // Notify all clients in the session that history was cleared
      io.to(sessionId).emit("historyCleared", { sessionId });
      
    } catch (error) {
      console.error("Error clearing history:", error);
      socket.emit("error", { 
        message: "Failed to clear chat history" 
      });
    }
  });

  // Handle disconnection
  socket.on("disconnect", (reason) => {
    console.log(`User ${socket.id} disconnected: ${reason}`);
  });

  // Handle connection errors
  socket.on("connect_error", (error) => {
    console.error("Socket connection error:", error);
  });
});

// Error handling middleware
app.use((error, req, res, next) => {
  console.error("Express error:", error);
  res.status(500).json({
    error: "Internal server error",
    message: error.message,
    timestamp: new Date().toISOString()
  });
});

// Handle unhandled promise rejections
process.on('unhandledRejection', (reason, promise) => {
  console.error('Unhandled Rejection at:', promise, 'reason:', reason);
});

// Handle uncaught exceptions
process.on('uncaughtException', (error) => {
  console.error('Uncaught Exception:', error);
  process.exit(1);
});

// Graceful shutdown
process.on('SIGTERM', () => {
  console.log('SIGTERM received. Shutting down gracefully...');
  server.close(() => {
    console.log('Server closed');
    process.exit(0);
  });
});

// Server listen
const PORT = process.env.PORT || 5000;
server.listen(PORT, () => {
  console.log(`Server running on http://localhost:${PORT}`);
  console.log(`Environment: ${process.env.NODE_ENV || 'development'}`);
});

module.exports = { app, server, io };