import type { Express } from "express";
import { createServer, type Server } from "http";
import { storage } from "./storage";

export async function registerRoutes(app: Express): Promise<Server> {
  app.all("/api/*", async (req, res) => {
    const apiPath = req.path.replace('/api', '');
    const pythonApiUrl = `http://localhost:8000/api${apiPath}`;
    
    try {
      let body = undefined;
      if (req.method !== 'GET' && req.method !== 'HEAD' && req.rawBody) {
        // Use raw body buffer directly to avoid JSON parsing/stringification issues
        body = (req.rawBody as Buffer).toString('utf-8');
      }
      
      const headers: Record<string, string> = {
        ...req.headers as Record<string, string>,
      };
      // Always use application/json for API requests
      if (req.method !== 'GET' && req.method !== 'HEAD') {
        headers['content-type'] = 'application/json';
      }
      // Remove problematic headers that cause issues with fetch
      delete headers['content-length'];
      delete headers['host'];
      
      const response = await fetch(pythonApiUrl, {
        method: req.method,
        headers,
        body,
      });
      
      const data = await response.json();
      res.status(response.status).json(data);
    } catch (error) {
      console.error('Error proxying to Python API:', error);
      res.status(500).json({ error: 'Failed to connect to API backend' });
    }
  });

  const httpServer = createServer(app);

  return httpServer;
}
