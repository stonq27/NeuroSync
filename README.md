# 🧠 NeuroSync - Your AI Brain Twin

 **Your second brain that remembers everything, researches instantly, and grows with you.**

## 🎯 What is NeuroSync?

NeuroSync is a lifelong AI memory companion that acts as your digital brain twin. It remembers every conversation, connects concepts across your knowledge, and evolves as you learn.

### ✨ Why NeuroSync?
- 🧠 **Never forget** - Persistent memory that grows with you
- 🔍 **Instant expertise** - Real-time research on any topic  
- 📊 **Visual knowledge** - Interactive graph of your understanding
- 💬 **Natural conversations** - Chat with context-aware AI
- 🎓 **Smart learning** - Flashcards, quizzes, and study plans

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- Node.js 16+
- Google Gemini API key
- Pinecone API key

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/stonqz27/neurosync.git
cd neurosync

Backend Setup
cd backend
pip install -r requirements.txt

# Set up environment variables
echo "GOOGLE_API_KEY=your_gemini_key_here" > .env
echo "PINECONE_API_KEY=your_pinecone_key_here" >> .env

# Start backend server
uvicorn app.main:app --reload

Frontend Setup
cd frontend
npm install
npm start

API Docs: http://localhost:8000/docs

Frontend:http://http://localhost:5173

🎮 How to Use
1. Upload Your Knowledge
Drag & drop PDFs, text files, or images

Watch your memory graph grow instantly

All content becomes searchable forever

2. Chat Naturally
text
You: "Explain quantum computing basics"
NeuroSync: Researches and explains + adds to memory

You: "Create flashcards from my uploaded notes"  
NeuroSync: Generates personalized study tools

You: "What's the latest on SpaceX rockets?"
NeuroSync: Fetches real-time updates + remembers for later
3. Explore Your Memory Graph
Visualize connections between concepts

Right-click nodes to quiz, delete, or explore

Watch your knowledge expand over time

4. Study Smarter
Flashcards: AI-generated from your content

Quizzes: Test your knowledge on any topic

Study Plans: Personalized learning paths

Research Mode: Deep dives with sources

🛠 Tech Stack
Layer	Technology
Frontend	React, Vis.js, CSS3
Backend	FastAPI, Python, Uvicorn
AI/ML	Google Gemini, Sentence Transformers
Database	Pinecone (Vector DB)
APIs	Wikipedia, DuckDuckGo Search
File Processing	PyPDF, Image Analysis
📁 Project Structure
text
neurosync/
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI server & endpoints
│   │   ├── embeddings.py     # Vector embeddings & memory
│   │   └── llm_client.py     # Gemini AI integration
│   └── requirements.txt      # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── App.jsx          # Main React component
│   │   ├── MemoryGraph.jsx  # Interactive knowledge graph
│   │   └── App.css          # Styling and themes
│   └── package.json         # Node dependencies
└── README.md
🔧 API Endpoints
Endpoint	Method	Description
/chat	POST	Natural conversations with memory
/process	POST	Upload files or ask questions
/memory	GET	Get user's knowledge graph
/quiz_node	POST	Generate quiz from specific memory
/search	GET	Web research with summarization
🎥 Demo Scenarios
🎓 For Students
python
# Upload lecture notes → Ask questions → Get flashcards → Ace exams
1. Upload CS textbook PDF
2. "Explain neural networks like I'm 15"
3. "Create quiz for midterm"
4. Right-click → "Quiz this node"
💼 For Professionals
python
# Research → Remember → Apply → Repeat  
1. "Latest project management trends 2024"
2. Upload meeting notes PDF  
3. "Generate risk assessment checklist"
4. All knowledge stays forever
🧩 For Curious Minds
python
# Learn anything from scratch
1. "Explain quantum physics basics"
2. "How does blockchain work?"
3. "Create learning path for AI"
4. Watch knowledge graph grow
🚨 Troubleshooting
Common Issues:

ModuleNotFoundError: Run pip install -r requirements.txt

API Key Error: Check .env file exists with correct keys

CORS Error: Ensure backend is running on port 8000

Memory Graph Not Loading: Check Pinecone connection

Need Help?

Check API docs: http://localhost:8000/docs

Verify all services are running

Ensure no port conflicts (3000, 8000)

🤝 Contributing
We love contributions! Here's how to help:

Fork the repository

Create a feature branch (git checkout -b feature/amazing-feature)

Commit your changes (git commit -m 'Add amazing feature')

Push to the branch (git push origin feature/amazing-feature)

Open a Pull Request

📄 License
This project is licensed under the MIT License - see the LICENSE file for details.

🙏 Acknowledgments
Built for learning and productivity

Inspired by the forgetting curve and spaced repetition

Thanks to Google Gemini and Pinecone for amazing APIs

