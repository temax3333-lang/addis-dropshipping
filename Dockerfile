FROM n8nio/n8n:latest

# Set working directory
WORKDIR /home/node

# Create data directory for persistence
RUN mkdir -p /home/node/.n8n

# Set environment variables
ENV N8N_PORT=5678
ENV N8N_PROTOCOL=https
ENV NODE_ENV=production

# Expose port
EXPOSE 5678

# Start n8n
CMD ["n8n"]
