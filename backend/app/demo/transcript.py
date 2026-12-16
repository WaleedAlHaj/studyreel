"""Transcript for the made-up sample lecture, so "Ask the lecture" can be tried without an API key."""
from app.core.models import TranscriptChunk as T

DEMO_TRANSCRIPT = [
    T(start=0, end=60, text="Today we're looking at recursion. A recursive function is simply a function that calls itself to solve a smaller version of the same problem."),
    T(start=60, end=180, text="You'll see recursion everywhere: walking a tree of folders, sorting with merge sort, or mathematical definitions like factorial, where factorial of n is n times factorial of n minus one."),
    T(start=180, end=300, text="Every recursive function has two parts. The base case is where we can answer directly without calling ourselves again. The recursive case calls the same function on a smaller input."),
    T(start=300, end=380, text="Every recursive function needs a base case. Remember this. Without it, nothing ever stops the chain of calls. For factorial the base case is n equals 1, where we just return 1."),
    T(start=380, end=470, text="The recursive case must make progress. Each call has to move closer to the base case, for example by calling factorial of n minus one. If the input doesn't shrink, you never reach the base case."),
    T(start=470, end=540, text="Expect a question on base cases on the midterm. I want you to be able to identify the base case and the recursive case in any function I give you."),
    T(start=540, end=650, text="So how does the computer keep track of all these calls? It uses the call stack. Every time a function is called, a new stack frame is pushed. The frame stores that call's arguments and local variables."),
    T(start=650, end=760, text="If you understand the call stack, recursion stops being magic. Each call has its own frame, so factorial of 3 and factorial of 2 each have their own n. They don't overwrite each other."),
    T(start=760, end=840, text="When a function returns, its stack frame is popped off the stack and control goes back to the caller, which picks up exactly where it left off."),
    T(start=840, end=930, text="Let's trace factorial of 4. factorial(4) calls factorial(3), which calls factorial(2), which calls factorial(1). That's four frames on the stack."),
    T(start=930, end=1000, text="factorial(1) is the base case and returns 1. Notice nothing has been multiplied yet. The multiplication only happens on the way back up, after the base case returns."),
    T(start=1000, end=1080, text="Let me trace that again, slower this time. factorial(2) gets 1 back and returns 2 times 1, which is 2. factorial(3) returns 3 times 2, which is 6. factorial(4) returns 4 times 6, which is 24."),
    T(start=1080, end=1140, text="So the stack grows down to the base case, then the results flow back up as each frame returns and is popped."),
    T(start=1140, end=1210, text="What happens if the base case is missing? The function keeps calling itself forever, pushing a new frame every time."),
    T(start=1210, end=1290, text="The most common mistake is forgetting to shrink the problem. If you call factorial(n) inside factorial(n) instead of factorial(n minus 1), you never get closer to the base case, even if it exists."),
    T(start=1290, end=1380, text="Stack overflow errors will be on the exam. A stack overflow happens when the call stack runs out of space because there are too many frames, usually from recursion that never stops."),
    T(start=1380, end=1440, text="In Python you'll see a RecursionError about maximum recursion depth. In Java it's a StackOverflowError. Same idea: too many nested calls."),
    T(start=1440, end=1530, text="Any recursive function can be rewritten as a loop. Factorial with a loop just multiplies a running total from 1 up to n."),
    T(start=1530, end=1620, text="Loops don't grow the call stack, because they reuse one frame. So for very deep problems a loop avoids stack overflow. Know when a loop is the better choice."),
    T(start=1620, end=1680, text="Recursion is clearer for nested structures like trees and for divide and conquer algorithms. Pick whichever is clearer, but keep the depth in mind."),
    T(start=1680, end=1800, text="To recap: recursion needs a base case and progress toward it, the call stack is what makes it work, and if it never stops you get a stack overflow. Loops are the alternative."),
]
