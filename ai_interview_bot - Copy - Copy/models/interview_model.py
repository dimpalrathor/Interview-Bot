import json
import random
import re
from textblob import TextBlob
import nltk
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
import string
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

# Download required NLTK data
try:
    nltk.download('punkt', quiet=True)
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt_tab', quiet=True)
except:
    pass

class InterviewModel:
    def __init__(self):
        self.questions = self.load_questions()
        self.stop_words = set(stopwords.words('english'))
        self.vectorizer = TfidfVectorizer(stop_words='english')
    
    def load_questions(self):
        """Load questions from database.jsonl with robust error handling"""
        questions = []
        try:
            with open('database.jsonl', 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        try:
                            question_data = json.loads(line)
                            # Ensure we have required fields
                            if 'question' in question_data:
                                # Get the ACTUAL correct answer from database
                                actual_answer = self.get_actual_correct_answer(question_data['question'])
                                if actual_answer:
                                    question_data['ideal_answer'] = actual_answer
                                else:
                                    # If no specific answer found, use fallback
                                    question_data['ideal_answer'] = self.get_ideal_answer_fallback(question_data['question'])
                                
                                # Set category if not present
                                if 'category' not in question_data:
                                    # Auto-detect category based on question content
                                    question_data['category'] = self.detect_category(question_data['question'])
                                    
                                questions.append(question_data)
                        except json.JSONDecodeError as e:
                            print(f"⚠️ Skipping invalid JSON line: {e}")
                            continue
            
            print(f"✅ Loaded {len(questions)} questions from database")
            
            # If no questions loaded, create default ones
            if len(questions) == 0:
                print("⚠️ No valid questions found in database, creating default questions...")
                questions = self.create_default_questions()
                
        except FileNotFoundError:
            print("❌ Database file not found, creating default questions...")
            questions = self.create_default_questions()
        except Exception as e:
            print(f"❌ Error loading questions: {e}")
            questions = self.create_default_questions()
            
        return questions
    
    def detect_category(self, question):
        """Auto-detect question category based on content"""
        question_lower = question.lower()
        
        # DSA keywords
        dsa_keywords = ['array', 'linked list', 'tree', 'graph', 'algorithm', 'data structure', 
                       'sorting', 'searching', 'binary', 'hash', 'stack', 'queue', 'complexity',
                       'time complexity', 'space complexity', 'big o', 'recursion', 'dynamic programming',
                       'breadth-first', 'depth-first', 'dijkstra', 'binary search', 'quick sort',
                       'merge sort', 'bubble sort', 'heap', 'binary tree', 'avl', 'red-black']
        
        # ML keywords
        ml_keywords = ['machine learning', 'neural network', 'deep learning', 'regression', 'classification',
                      'clustering', 'supervised', 'unsupervised', 'reinforcement', 'loss function',
                      'activation function', 'backpropagation', 'convolutional', 'recurrent', 'random forest',
                      'svm', 'k-means', 'gradient descent', 'overfitting', 'underfitting']
        
        # Programming keywords
        programming_keywords = ['python', 'java', 'javascript', 'c++', 'programming', 'code', 'function',
                               'object-oriented', 'oop', 'inheritance', 'polymorphism', 'encapsulation']
        
        dsa_count = sum(1 for keyword in dsa_keywords if keyword in question_lower)
        ml_count = sum(1 for keyword in ml_keywords if keyword in question_lower)
        programming_count = sum(1 for keyword in programming_keywords if keyword in question_lower)
        
        if dsa_count > ml_count and dsa_count > programming_count:
            return "data_structures"
        elif ml_count > dsa_count and ml_count > programming_count:
            return "machine_learning"
        elif programming_count > dsa_count and programming_count > ml_count:
            return "programming"
        else:
            return "general"
    
    def get_actual_correct_answer(self, question_text):
        """Get the ACTUAL correct answer from database, not generic template"""
        try:
            with open('database.jsonl', 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        question_data = json.loads(line)
                        if question_data.get('question', '').strip() == question_text.strip():
                            # Try multiple possible field names for the actual answer
                            actual_answer = (question_data.get('answer') or 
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
                            
                            if actual_answer and actual_answer not in generic_answers:
                                print(f"✅ Found ACTUAL correct answer in database for: {question_text}")
                                return actual_answer
            print(f"⚠️ No actual correct answer found in database for: {question_text}")
            return None
        except Exception as e:
            print(f"❌ Error reading database for actual correct answer: {e}")
            return None
    
    def get_ideal_answer_fallback(self, question):
        """Fallback method to get ideal answer from comprehensive dictionary"""
        # Comprehensive technical questions and their ideal answers
        ideal_answers = {
            # Machine Learning Questions
            "What is the purpose of the loss function in machine learning?": "The loss function measures the difference between predicted values and actual values. It helps the model learn by minimizing this error during training.",
            
            "Can you explain the difference between a feature and a label in machine learning?": "Features are input variables used for prediction, while labels are the output variables we want to predict.",
            
            "How does a confusion matrix contribute to evaluating the performance of a classification model?": "A confusion matrix shows true positives, true negatives, false positives, and false negatives to evaluate classification model performance.",
            
            "What is the purpose of the term 'activation function' in a neural network?": "Activation functions introduce non-linearity to neural networks, allowing them to learn complex patterns.",
            
            "What is the training and testing process in machine learning?": "Training involves teaching the model with data, while testing evaluates its performance on unseen data.",
            
            # Data Structures Questions
            "What is an array and how does it differ from a linked list?": "An array is a contiguous block of memory storing elements of the same type, allowing O(1) access but fixed size. A linked list uses nodes with pointers, allowing dynamic size but O(n) access.",
            
            "Explain time complexity and space complexity": "Time complexity measures how runtime grows with input size (Big O notation). Space complexity measures how memory usage grows with input size.",
            
            "What is a binary search tree?": "A binary search tree is a tree data structure where each node has at most two children, and for any node, all left descendants are smaller and right descendants are larger.",
            
            "How does quicksort work?": "Quicksort uses a divide-and-conquer approach: choose a pivot, partition the array around the pivot, and recursively sort the subarrays.",
            
            "What is dynamic programming?": "Dynamic programming breaks problems into overlapping subproblems, solves each once, and stores solutions to avoid recomputation.",
            
            "Explain hash tables and their time complexity": "Hash tables use a hash function to map keys to array indices, providing O(1) average case for insert, delete, and search operations.",
            
            "What is the difference between BFS and DFS?": "BFS explores level by level using a queue, while DFS explores as far as possible along each branch using a stack or recursion.",
            
            "How does a stack differ from a queue?": "Stack is LIFO (Last In First Out), while queue is FIFO (First In First Out).",
            
            "What is a graph and how is it represented?": "A graph consists of vertices and edges. It can be represented using adjacency matrix or adjacency list.",
            
            "Explain Dijkstra's algorithm": "Dijkstra's algorithm finds the shortest path from a source vertex to all other vertices in a weighted graph with non-negative weights.",
            
            # Programming Questions
            "What is Python?": "Python is a high-level, interpreted programming language known for its simplicity and readability. It's widely used for web development, data analysis, artificial intelligence, and scientific computing.",
            
            "Explain object-oriented programming": "Object-oriented programming is a programming paradigm based on the concept of objects, which can contain data and code. Key principles include encapsulation, inheritance, and polymorphism.",
            
            "What are the differences between list and tuple in Python?": "Lists are mutable (can be modified) while tuples are immutable. Lists use square brackets [], tuples use parentheses ().",
            
            "Explain recursion with an example": "Recursion is when a function calls itself. Example: factorial calculation where n! = n * (n-1)! with base case 0! = 1."
        }
        
        # Try to find a matching question (case insensitive, partial match)
        question_lower = question.lower()
        for key in ideal_answers:
            if key.lower() in question_lower or question_lower in key.lower():
                print(f"✅ Found specific ideal answer in fallback dictionary for: {question}")
                return ideal_answers[key]
        
        # Generic fallback for unknown questions
        print(f"⚠️ No ideal answer found for: {question}, using generic fallback")
        return f"A good answer should explain: {question}"
    
    def create_default_questions(self):
        """Create default questions if database file doesn't exist or is empty"""
        default_questions = [
            {
                "question": "What is the purpose of the loss function in machine learning?", 
                "category": "machine_learning",
                "ideal_answer": self.get_ideal_answer_fallback("What is the purpose of the loss function in machine learning?")
            },
            {
                "question": "What is an array and how does it differ from a linked list?", 
                "category": "data_structures",
                "ideal_answer": self.get_ideal_answer_fallback("What is an array and how does it differ from a linked list?")
            },
            {
                "question": "Explain time complexity and space complexity", 
                "category": "data_structures",
                "ideal_answer": self.get_ideal_answer_fallback("Explain time complexity and space complexity")
            },
            {
                "question": "What is Python?", 
                "category": "programming",
                "ideal_answer": self.get_ideal_answer_fallback("What is Python?")
            },
            {
                "question": "What is a binary search tree?", 
                "category": "data_structures",
                "ideal_answer": self.get_ideal_answer_fallback("What is a binary search tree?")
            }
        ]
        
        # Save default questions to file WITH actual ideal answers
        try:
            with open('database.jsonl', 'w', encoding='utf-8') as f:
                for q in default_questions:
                    # Include the actual ideal_answer in the saved data
                    q_to_save = q.copy()
                    # Make sure we save it with the 'answer' field that your database expects
                    q_to_save['answer'] = q['ideal_answer']
                    f.write(json.dumps(q_to_save, ensure_ascii=False) + '\n')
            print(f"✅ Created database with {len(default_questions)} default questions")
        except Exception as e:
            print(f"❌ Warning: Could not create database file: {e}")
            
        return default_questions
    
    def get_question(self, used_questions=None):
        """Get a random question that hasn't been used recently"""
        if used_questions is None:
            used_questions = []
        
        # Filter available questions
        available_questions = [q for q in self.questions if q['question'] not in used_questions]
        
        if not available_questions:
            # If all questions used, start over but exclude very recent ones
            if len(used_questions) > 5:
                available_questions = [q for q in self.questions if q['question'] not in used_questions[-3:]]
            else:
                available_questions = self.questions
        
        if available_questions:
            selected_question = random.choice(available_questions)
            print(f"🎯 Selected question: {selected_question['question']} (Category: {selected_question.get('category', 'general')})")
            return selected_question
        else:
            # Fallback: return any question
            if self.questions:
                return random.choice(self.questions)
            else:
                # Last resort fallback
                return {
                    "question": "Tell me about yourself and your experience.",
                    "category": "general",
                    "ideal_answer": "A good answer should include your background, relevant experience, skills, and career interests."
                }
    
    def evaluate_answer(self, question, user_answer):
        """Evaluate user's answer against the ideal answer with category-specific scoring"""
        if not user_answer or user_answer.lower() in ['no valid answer provided', 'timeout', 'unknown', 'error']:
            return self.create_empty_evaluation(question)
        
        # Get the ACTUAL ideal answer (not generic template)
        ideal_answer = question.get('ideal_answer', '')
        category = question.get('category', 'general')
        
        # REDUCED LOGGING: Only log basic info, not detailed answers
        print(f"🔍 Evaluating answer for: {question['question'][:50]}...")
        print(f"🏷️ Category: {category}")
        
        # Category-specific scoring
        score = self.category_specific_scoring(user_answer, ideal_answer, question['question'], category)
        
        # Determine correctness
        is_correct = score >= 5.0
        correctness = "RIGHT" if is_correct else "WRONG"
        
        # Generate detailed feedback
        feedback = self.generate_detailed_feedback(score, user_answer, ideal_answer, category)
        
        # Extract key concepts for analysis
        matched_keywords, missing_keywords = self.extract_key_concepts(user_answer, ideal_answer, category)
        
        evaluation_result = {
            'score': score,
            'correctness': correctness,
            'similarity_score': 0,
            'matched_keywords': matched_keywords,
            'missing_keywords': missing_keywords,
            'keyword_score': len(matched_keywords) / max(1, len(matched_keywords) + len(missing_keywords)) * 10,
            'sentiment_score': 0,
            'word_count': len(user_answer.split()),
            'ideal_answer': ideal_answer,
            'is_correct': is_correct,
            'feedback': feedback,
            'category': category
        }
        
        # REDUCED LOGGING: Only log final score, not detailed analysis
        print(f"📊 Evaluation result: Score {evaluation_result['score']}/10")
        
        return evaluation_result
    
    def category_specific_scoring(self, user_answer, ideal_answer, question, category):
        """
        Smart scoring based on category-specific requirements
        """
        user_lower = user_answer.lower()
        ideal_lower = ideal_answer.lower() if ideal_answer else ""
        
        # Base score starts at 5 for any reasonable answer
        base_score = 5.0
        
        # Get category-specific concepts
        category_concepts = self.get_category_concepts(category, question)
        mentioned_concepts = [concept for concept in category_concepts if concept in user_lower]
        
        # Bonus for key concepts mentioned
        bonus_points = len(mentioned_concepts) * 0.5
        print(f"🔑 Key concepts mentioned: {mentioned_concepts} (+{bonus_points} bonus)")
        
        # Bonus for answer length and structure
        word_count = len(user_answer.split())
        if word_count > 20:
            length_bonus = 2.0
        elif word_count > 10:
            length_bonus = 1.0
        else:
            length_bonus = 0.0
        
        # Bonus for using technical terms specific to category
        technical_terms = self.get_technical_terms(category)
        technical_bonus = sum(1 for term in technical_terms if term in user_lower) * 0.3
        
        # Category-specific bonuses
        category_bonus = 0
        if category == "data_structures":
            # Extra points for mentioning time/space complexity in DSA questions
            complexity_terms = ["o(1)", "o(n)", "o(log n)", "o(n^2)", "time complexity", "space complexity", "big o"]
            complexity_bonus = sum(1 for term in complexity_terms if term in user_lower) * 0.4
            category_bonus += complexity_bonus
            
        elif category == "machine_learning":
            # Extra points for mentioning evaluation metrics in ML questions
            ml_metrics = ["accuracy", "precision", "recall", "f1 score", "confusion matrix", "roc curve", "auc"]
            metrics_bonus = sum(1 for term in ml_metrics if term in user_lower) * 0.4
            category_bonus += metrics_bonus
        
        # Calculate total score
        total_score = base_score + bonus_points + length_bonus + technical_bonus + category_bonus
        
        # Cap at 10
        total_score = min(10.0, total_score)
        
        # Round to nearest 0.5
        total_score = round(total_score * 2) / 2
        
        print(f"📈 Score breakdown: Base=5.0, Concepts=+{bonus_points}, Length=+{length_bonus}, Technical=+{technical_bonus}, Category=+{category_bonus}")
        
        return total_score
    
    def get_category_concepts(self, category, question):
        """Get category-specific key concepts"""
        question_lower = question.lower()
        
        if category == "data_structures":
            # DSA concepts
            dsa_concepts = {
                "array": ["array", "index", "contiguous", "memory"],
                "linked list": ["linked list", "node", "pointer", "next"],
                "tree": ["tree", "node", "root", "leaf", "binary", "bst"],
                "graph": ["graph", "vertex", "edge", "adjacency"],
                "sorting": ["sort", "sorted", "order", "algorithm"],
                "searching": ["search", "find", "lookup", "algorithm"],
                "time complexity": ["time complexity", "big o", "o(", "complexity"],
                "hash": ["hash", "hash table", "hash map", "key-value"]
            }
            
            for key in dsa_concepts:
                if key in question_lower:
                    return dsa_concepts[key]
            
            return ["algorithm", "data structure", "efficiency", "complexity"]
            
        elif category == "machine_learning":
            # ML concepts
            ml_concepts = {
                "loss function": ["loss", "error", "cost", "minimize"],
                "neural network": ["neural", "network", "layer", "neuron"],
                "training": ["train", "learning", "model", "fit"],
                "classification": ["classify", "category", "label", "predict"],
                "regression": ["regression", "predict", "continuous", "value"]
            }
            
            for key in ml_concepts:
                if key in question_lower:
                    return ml_concepts[key]
            
            return ["machine learning", "model", "data", "prediction"]
            
        elif category == "programming":
            return ["code", "program", "language", "syntax", "compile", "execute"]
            
        else:
            return ["explain", "describe", "understand", "concept"]
    
    def get_technical_terms(self, category):
        """Get category-specific technical terms"""
        if category == "data_structures":
            return ["algorithm", "data structure", "time complexity", "space complexity", "big o", 
                   "array", "linked list", "tree", "graph", "hash", "stack", "queue",
                   "binary search", "quick sort", "merge sort", "dynamic programming"]
        
        elif category == "machine_learning":
            return ["machine learning", "neural network", "training", "testing", "model",
                   "feature", "label", "prediction", "classification", "regression"]
        
        elif category == "programming":
            return ["python", "java", "javascript", "function", "class", "object",
                   "variable", "loop", "conditional", "syntax"]
        
        else:
            return ["concept", "explanation", "understanding", "knowledge"]
    
    def extract_key_concepts(self, user_answer, ideal_answer, category):
        """Extract key concepts mentioned and missing from user's answer"""
        user_lower = user_answer.lower()
        ideal_lower = ideal_answer.lower() if ideal_answer else ""
        
        # Get relevant concepts based on category
        relevant_concepts = self.get_technical_terms(category)
        
        # Also extract key nouns from ideal answer
        if ideal_answer:
            try:
                words = word_tokenize(ideal_lower)
                pos_tags = nltk.pos_tag(words)
                nouns = [word for word, pos in pos_tags if pos.startswith('NN') and len(word) > 3]
                relevant_concepts.extend(nouns)
            except:
                pass
        
        # Remove duplicates and filter
        relevant_concepts = list(set([concept for concept in relevant_concepts if len(concept) > 3]))
        
        # Find matched and missing concepts
        matched_keywords = [concept for concept in relevant_concepts if concept in user_lower]
        missing_keywords = [concept for concept in relevant_concepts if concept not in user_lower]
        
        # Limit to top concepts
        matched_keywords = matched_keywords[:8]
        missing_keywords = missing_keywords[:8]
        
        return matched_keywords, missing_keywords
    
    def generate_detailed_feedback(self, score, user_answer, ideal_answer, category):
        """Generate detailed feedback based on score and category"""
        word_count = len(user_answer.split())
        
        if score >= 8.5:
            base_feedback = "Excellent answer! Very accurate and complete."
        elif score >= 7.0:
            base_feedback = "Very good answer! Covers the main concepts correctly."
        elif score >= 6.0:
            base_feedback = "Good answer! Understands the key points."
        elif score >= 5.0:
            base_feedback = "Reasonable answer. Basic understanding shown."
        elif score >= 3.0:
            base_feedback = "Partial understanding. Some relevant points mentioned."
        else:
            base_feedback = "Needs improvement. Review the topic and try again."
        
        # Category-specific feedback
        category_feedback = ""
        if category == "data_structures":
            if score < 7.0:
                category_feedback = " For DSA questions, try to mention time/space complexity and practical applications."
        elif category == "machine_learning":
            if score < 7.0:
                category_feedback = " For ML questions, include specific algorithms or evaluation metrics when relevant."
        elif category == "programming":
            if score < 7.0:
                category_feedback = " For programming questions, provide code examples or syntax details when possible."
        
        # Length feedback
        length_feedback = ""
        if word_count < 10 and score < 7.0:
            length_feedback = " Try to provide more detailed explanations with examples."
        elif word_count > 50:
            length_feedback = " Good level of detail in your answer."
        
        return base_feedback + category_feedback + length_feedback
    
    def calculate_similarity(self, text1, text2):
        """Old method - kept for compatibility but not used in new scoring"""
        return 0.0
    
    def preprocess_text(self, text):
        """Preprocess text"""
        if not text:
            return ""
        return ' '.join(text.lower().split())
    
    def create_empty_evaluation(self, question=None):
        """Create evaluation for empty answers"""
        ideal_answer = question.get('ideal_answer', 'No model answer available.') if question else 'No model answer available.'
        category = question.get('category', 'general') if question else 'general'
        
        return {
            'score': 0.0,
            'correctness': "WRONG",
            'similarity_score': 0.0,
            'matched_keywords': [],
            'missing_keywords': [],
            'keyword_score': 0.0,
            'sentiment_score': 0.0,
            'word_count': 0,
            'ideal_answer': ideal_answer,
            'is_correct': False,
            'feedback': "No answer provided.",
            'category': category
        }