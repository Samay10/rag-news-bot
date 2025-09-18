CREATE TABLE messages (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id VARCHAR(255),
    user VARCHAR(255),
    text TEXT,
    timestamp DATETIME
);