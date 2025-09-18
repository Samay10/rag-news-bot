const redis = require("redis");

// Create Redis client with error handling
const redisClient = redis.createClient({
  host: process.env.REDIS_HOST || "localhost",
  port: process.env.REDIS_PORT || 6379,
  db: 0,
  retry_strategy: (options) => {
    if (options.error && options.error.code === "ECONNREFUSED") {
      console.error("Redis connection refused");
      return new Error("Redis server connection refused");
    }
    if (options.total_retry_time > 1000 * 60 * 60) {
      console.error("Redis retry time exhausted");
      return new Error("Redis retry time exhausted");
    }
    if (options.attempt > 10) {
      console.error("Redis max attempts reached");
      return new Error("Redis max attempts reached");
    }
    // Retry after delay
    return Math.min(options.attempt * 100, 3000);
  },
});

// Event handlers
redisClient.on("connect", () => {
  console.log("Connected to Redis");
});

redisClient.on("error", (err) => {
  console.error("Redis Client Error:", err);
});

redisClient.on("ready", () => {
  console.log("Redis Client Ready");
});

redisClient.on("reconnecting", () => {
  console.log("Redis Client Reconnecting");
});

// Connect to Redis
(async () => {
  try {
    await redisClient.connect();
  } catch (error) {
    console.error("Failed to connect to Redis:", error);
    process.exit(1);
  }
})();

module.exports = redisClient;