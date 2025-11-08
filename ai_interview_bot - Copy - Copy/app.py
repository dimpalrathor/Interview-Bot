import streamlit as st
import time
import datetime
import json
import random
from models.interview_model import InterviewModel
from utils.evaluation_utils import EvaluationReport
from utils.audio_utils import AudioHandler
from utils.voice_config import VoiceConfig


# ==========================================================
#   Voice + UI Integrated AI Interview Bot
# ==========================================================
class VoiceInterviewBot:
    def __init__(self, question_limit=5):
        """Initialize interview bot, models, and voice systems."""
        self.model = InterviewModel()
        self.voice_config = VoiceConfig()
        self.question_limit = question_limit
        
        # Initialize audio with error handling
        try:
            self.audio = AudioHandler()
            self.voice_available = True
            print("✅ Audio handler created successfully")
        except Exception as e:
            print(f"❌ Audio initialization failed: {e}")
            self.audio = None
            self.voice_available = False

        self.session_data = {
            "session_id": f"INT-{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "questions": [],
            "start_time": time.time(),
            "end_time": None
        }

    def get_correct_answer_from_database(self, question_text):
        """Get correct answer directly from database.jsonl file"""
        try:
            with open('database.jsonl', 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        question_data = json.loads(line)
                        # Check if this line contains our question
                        if question_data.get('question', '').strip() == question_text.strip():
                            # Try different possible field names for the answer
                            correct_answer = (question_data.get('answer') or 
                                            question_data.get('ideal_answer') or 
                                            question_data.get('correct_answer') or
                                            question_data.get('ideal_answer_text', '') or
                                            question_data.get('model_answer', ''))
                            
                            # Skip generic template answers
                            generic_answers = [
                                "A good answer should address all aspects of the question, provide specific examples where relevant, ...",
                                "The ideal answer should provide a clear, accurate explanation of the concept.",
                                "No correct answer available in database."
                            ]
                            
                            if correct_answer and correct_answer not in generic_answers:
                                print(f"✅ Found correct answer in database for: {question_text}")
                                return correct_answer
                            
                            # If we found the question but answer is generic, return a basic answer
                            return f"Answer should explain: {question_text}"
            
            print(f"⚠️ No correct answer found in database for: {question_text}")
            return f"Answer should explain: {question_text}"
            
        except Exception as e:
            print(f"❌ Error reading database for correct answer: {e}")
            return f"Error loading correct answer. Please explain: {question_text}"

    # ------------------------------------------------------
    def start(self, ui_callback):
        """Run the full voice interview with optimized timing."""
        ui_callback(" Initializing interview...", "info")

        # Test voice system first if available
        voice_ok = False
        if self.voice_available and self.audio:
            ui_callback("🔊 Testing voice system...", "info")
            try:
                voice_ok = self.audio.test_voice()
                if voice_ok:
                    ui_callback("✅ Voice system test passed!", "info")
                else:
                    ui_callback("❌ Voice system test failed", "error")
            except Exception as e:
                ui_callback(f"❌ Voice test error: {e}", "error")
                voice_ok = False
        
        if not voice_ok:
            ui_callback("🔇 Continuing with text-only mode...", "info")
            self.voice_available = False
        else:
            self.voice_available = True

        # Initial welcome
        if self.voice_available:
            try:
                ui_callback("🔊 Starting voice welcome...", "info")
                self.audio.stop_current_speech()
                time.sleep(0.5)
                
                # Welcome messages
                welcome_ok = self.audio.speak_blocking("Hello! Welcome to your AI Interview.", timeout=5)
                if welcome_ok:
                    ui_callback(" Welcome message spoken", "info")
                time.sleep(0.5)
                
                instructions_ok = self.audio.speak_blocking("I will ask you some questions. Please answer after each one.", timeout=6)
                if instructions_ok:
                    ui_callback(" Instructions spoken", "info")
                time.sleep(0.5)
                    
            except Exception as e:
                ui_callback(f" Voice welcome failed: {e}", "error")
                self.voice_available = False
        else:
            ui_callback(" Welcome to your AI Interview!", "info")
            ui_callback(" I will ask you some questions. Please answer after each one.", "info")

        # Iterate through all questions
        for i in range(self.question_limit):
            question = self.model.get_question(
                [q["question"] for q in self.session_data["questions"]]
            )
            if not question:
                ui_callback(" No more questions available in database.", "info")
                break

            ui_callback(f" Question {i+1}: {question['question']}", "question")
            self.ask_question(i + 1, question, ui_callback)

        # End interview and show results
        self.show_results_dashboard(ui_callback)

    def ask_question(self, number, question, ui_callback):
        """Ask the question and record user's answer."""
        q_text = question["question"]
        full_question_text = f"Question {number}. {q_text}"

        # Stop any current speech
        if self.voice_available:
            try:
                self.audio.stop_current_speech()
                time.sleep(0.3)
            except Exception as e:
                ui_callback(f" Voice stop warning: {e}", "error")

        # Speak the question
        spoken_ok = False
        if self.voice_available:
            ui_callback(f" Speaking question {number}...", "info")
            
            try:
                # Use blocking speech for questions - this is critical
                spoken_ok = self.audio.speak_blocking(full_question_text, timeout=20)
                
                if spoken_ok:
                    ui_callback(" Question spoken successfully", "info")
                    # Brief pause after speaking question
                    time.sleep(0.5)
                else:
                    ui_callback(" Question speech failed", "error")
                    # Try fallback
                    ui_callback(" Trying fallback TTS...", "info")
                    spoken_ok = self.audio.speak_with_fallback(full_question_text, timeout=15)
                    
            except Exception as e:
                ui_callback(f" Question speech error: {e}", "error")
                spoken_ok = False

        
        
        # Prompt user to answer
        if self.voice_available and spoken_ok:
            try:
                prompt_ok = self.audio.speak_blocking("Please answer now.", timeout=15)
                if not prompt_ok:
                    ui_callback("💬 Please answer the question now", "info")
            except Exception as e:
                ui_callback("💬 Please answer the question now", "info")
        else:
            ui_callback("💬 Please answer the question now", "info")
        
        ui_callback("🎧 Listening for your answer...", "listening")

        # Listen for answer
        answer = "No valid answer provided"
        if self.audio and hasattr(self.audio, 'listen_for_speech'):
            try:
                stt_config = self.voice_config.get_stt_config()
                answer = self.audio.listen_for_speech(
                    timeout=stt_config.get("timeout", 8),
                    phrase_time_limit=stt_config.get("phrase_limit", 12)
                )
            except Exception as e:
                ui_callback(f" Listening failed: {e}", "error")
                answer = "error"

        # Process response
        if answer in ["timeout", "unknown", "error", ""]:
            ui_callback(" No valid response detected.", "error")
            if self.voice_available and spoken_ok:
                try:
                    self.audio.speak_text("I could not understand your response. Let's move to the next question.", priority=True)
                except:
                    pass
            answer = "No valid answer provided"
        else:
            ui_callback(f"🗣️ You said: {answer}", "answer")
            if self.voice_available and spoken_ok:
                try:
                    self.audio.speak_text("Got it. Thank you for your answer.", priority=True)
                except:
                    pass

        # Get correct answer from database (but don't display it yet)
        correct_answer = self.get_correct_answer_from_database(q_text)
        
        # Evaluate using the new flexible scoring system
        evaluation = self.model.evaluate_answer(question, answer)
        
        # Only show the score during interview, not the detailed feedback or correct answer
        ui_callback(f"📊 Score for this question: {evaluation['score']}/10", "score")
        
        self.session_data["questions"].append({
            "question": q_text,
            "category": question.get("category", "general"),
            "user_answer": answer,
            "evaluation": evaluation,
            "correct_answer": correct_answer
        })

    # ------------------------------------------------------
    def show_results_dashboard(self, ui_callback):
        """Display final results dashboard with detailed analysis."""
        self.session_data["end_time"] = time.time()
        
        ui_callback(" Generating detailed results analysis...", "info")
        
        # Calculate overall statistics
        total_questions = len(self.session_data["questions"])
        if total_questions == 0:
            ui_callback(" No questions were answered. Interview incomplete.", "error")
            return
            
        correct_answers = sum(1 for q in self.session_data["questions"] 
                            if q.get("evaluation", {}).get("is_correct", False))
        total_score = sum(q.get("evaluation", {}).get("score", 0) 
                         for q in self.session_data["questions"])
        average_score = total_score / total_questions if total_questions > 0 else 0
        duration = self.session_data["end_time"] - self.session_data["start_time"]

        # Display detailed analysis for each question in a scrollable section
        ui_callback("=" * 60, "done")
        ui_callback("📊 DETAILED QUESTION ANALYSIS", "done")
        ui_callback("=" * 60, "done")
        ui_callback("🔽 Scroll down to see all questions and answers", "info")
        
        # Create a scrollable container for all questions
        for i, q_data in enumerate(self.session_data["questions"], 1):
            eval_data = q_data.get("evaluation", {})
            user_answer = q_data.get("user_answer", "No answer provided")
            question_text = q_data.get("question", "")
            correct_answer = q_data.get("correct_answer", "No correct answer available")
            
            score = eval_data.get("score", 0)
            is_correct = eval_data.get("is_correct", False)
            feedback = eval_data.get("feedback", "No feedback available")
            
            ui_callback(f" QUESTION {i}: {question_text}", "question")
            ui_callback(f"    YOUR ANSWER: {user_answer}", "answer")
            ui_callback(f"    CORRECT ANSWER FROM DATABASE: {correct_answer}", "info")
            ui_callback(f"    SCORE: {score:.1f}/10", "score")
            ui_callback(f"    FEEDBACK: {feedback}", "info")
            ui_callback(f"    RESULT: {'✅ CORRECT' if is_correct else '❌ NEEDS IMPROVEMENT'}", "done" if is_correct else "error")
            ui_callback("-" * 50, "done")

        # Display final summary
        ui_callback(" FINAL RESULTS SUMMARY", "done")
        ui_callback("=" * 50, "done")
        ui_callback(f" Total Questions: {total_questions}", "done")
        ui_callback(f" Correct Answers: {correct_answers}", "done")
        ui_callback(f" Needs Improvement: {total_questions - correct_answers}", "done")
        ui_callback(f" Accuracy: {(correct_answers/total_questions)*100:.1f}%", "done")
        ui_callback(f" Average Score: {average_score:.1f}/10", "done")
        ui_callback(f"⏱ Time Taken: {self.format_duration(duration)}", "done")
        ui_callback("=" * 50, "done")

        # Performance feedback based on average score
        if average_score >= 8.0:
            performance_msg = "🎉 Outstanding performance! Excellent understanding of all concepts."
        elif average_score >= 7.0:
            performance_msg = "👍 Very good performance! Strong grasp of the topics."
        elif average_score >= 6.0:
            performance_msg = "💪 Good performance! Solid understanding with room for refinement."
        elif average_score >= 5.0:
            performance_msg = "📚 Average performance. Basic understanding shown."
        else:
            performance_msg = "📖 Needs more practice. Review the topics and try again."

        ui_callback(f" PERFORMANCE FEEDBACK: {performance_msg}", "done")
        ui_callback(" Interview completed! Thank you for participating.", "done")
        
        # Final voice message if voice was working
        if self.voice_available and self.audio:
            try:
                final_msg = f"Your interview results are ready. You got {correct_answers} out of {total_questions} questions correct, with an average score of {average_score:.1f} out of 10. {performance_msg}"
                self.audio.speak_blocking(final_msg, timeout=10)
            except:
                pass
        
        if self.audio:
            try:
                self.audio.stop_all_speech()
            except:
                pass

    def format_duration(self, seconds):
        """Format duration in seconds to minutes and seconds."""
        minutes = int(seconds // 60)
        seconds = int(seconds % 60)
        return f"{minutes} minutes {seconds} seconds"


# ==========================================================
#   Streamlit UI Integration
# ==========================================================
def main():
    """Main Streamlit frontend for the AI Interview Bot."""
    st.set_page_config(page_title="AI Interview Bot", page_icon="🎙️", layout="centered")
    st.title("🎙️ Voice-Driven AI Interview Bot")
    st.markdown(
        "<p style='color:gray;'>An automated voice interview system with flexible answer evaluation.</p>",
        unsafe_allow_html=True
    )

    # Database info
    try:
        with open('database.jsonl', 'r', encoding='utf-8') as f:
            questions = [json.loads(line) for line in f if line.strip()]
            st.sidebar.info(f"📊 Loaded {len(questions)} questions from database")
    except:
        st.sidebar.warning("⚠️ No database.jsonl found. Using default questions.")

    # Configuration
    st.subheader("⚙️ Interview Configuration")
    col1, col2, col3 = st.columns(3)
    with col1:
        q5 = st.button("5 Questions", use_container_width=True)
    with col2:
        q10 = st.button("10 Questions", use_container_width=True)
    with col3:
        q15 = st.button("15 Questions", use_container_width=True)

    question_limit = 5
    if q10:
        question_limit = 10
    elif q15:
        question_limit = 15

    # Session state
    if "bot" not in st.session_state:
        st.session_state.bot = VoiceInterviewBot(question_limit)
    if "log" not in st.session_state:
        st.session_state.log = []

    # Create a scrollable container for the interview log
    st.subheader("📝 Interview Session")
    
    # Create a container with fixed height for scrolling
    log_container = st.container()
    
    with log_container:
        # Display the interview log in a scrollable area
        st.markdown("""
        <style>
        .scrollable-log {
            max-height: 400px;
            overflow-y: auto;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 10px;
            background-color: #f9f9f9;
            margin-bottom: 20px;
        }
        </style>
        """, unsafe_allow_html=True)
        
        # Create the scrollable log area
        scrollable_log = st.empty()
        
        def update_ui(message, level="info"):
            st.session_state.log.append((message, level))
            
            # Update the scrollable log area
            with scrollable_log.container():
                st.markdown('<div class="scrollable-log">', unsafe_allow_html=True)
                
                # Display all log messages with appropriate styling
                for msg, lvl in st.session_state.log:
                    color = {
                        "info": "#03090c",
                        "question": "#1a237e", 
                        "answer": "#2e7d32",
                        "score": "#ff6f00",
                        "error": "#c62828",
                        "listening": "#00695c",
                        "done": "#4a148c"
                    }.get(lvl, "#555")
                    icon = {
                        "info": "ℹ️",
                        "question": "❓",
                        "answer": "💬",
                        "score": "⭐",
                        "error": "❌",
                        "listening": "🎧",
                        "done": "✅"
                    }.get(lvl, "•")
                    st.markdown(f"<p style='color:{color};font-size:16px;margin:2px;'>{icon} {msg}</p>", unsafe_allow_html=True)
                
                st.markdown('</div>', unsafe_allow_html=True)

    # Start Button
    if st.button("🚀 Start Interview", use_container_width=True, type="primary"):
        st.session_state.log.clear()
        st.session_state.bot = VoiceInterviewBot(question_limit)
        st.session_state.bot.start(update_ui)

    # Display current log if exists
    if st.session_state.log:
        update_ui("", "info")

    # Add some spacing
    st.markdown("<br>", unsafe_allow_html=True)

    # Scoring System Explanation
    with st.expander("📊 Understanding the Scoring System"):
        st.markdown("""
        ### How Your Answers Are Scored:
        
        **🎯 Flexible Scoring (0-10 points):**
        - **5.0 points**: Base score for any reasonable answer
        - **+0.5 points**: For each key concept mentioned
        - **+1-2 points**: For detailed explanations
        - **+0.3 points**: For using technical terms
        
        **📈 Score Ranges:**
        - **9-10**: Excellent - Complete and accurate
        - **7-8.5**: Very Good - Covers main concepts  
        - **6-6.5**: Good - Understands key points
        - **5-5.5**: Average - Basic understanding
        - **0-4.5**: Needs Improvement
        
        **💡 Important:** We focus on **meaning** not exact word matching!
        """)

if __name__ == "__main__":
    main()