# Teradata

**10 questions** · 5 drives · latest 1 Dec 2026 · [3 practice problems](../practice.md) · [← all companies](../README.md#companies)

**Asks about:** [OS/DBMS/CN MCQ](../topics/os-dbms-cn-mcq.md) 5 · [OA Format](../topics/oa-format.md) 3 · [Arrays](../topics/arrays.md) 2 · [Graphs](../topics/graphs.md) 1 · [Math](../topics/math.md) 1 · [Heaps](../topics/heaps.md) 1 · [Greedy](../topics/greedy.md) 1 · [Sorting](../topics/sorting.md) 1 · +3 more  
**Seen at:** IIT BHU

<details>
<summary><b>Contents</b>: every drive and question, newest first</summary>

- [2026-12-01 · Unknown · Unknown](#2026-12-01--unknown--unknown)
  - [Teradata OA pattern: 3 coding questions](#q1-teradata-oa-pattern-3-coding-questions)
- [2026-12-01 · Unknown · Unknown · Interview](#2026-12-01--unknown--unknown--interview)
  - [Teradata technical interview topics](#q1-teradata-technical-interview-topics)
- [2026-11-15 · Unknown · FTE · Other round](#2026-11-15--unknown--fte--other-round)
  - [Explain channel driver in Teradata](#q1-explain-channel-driver-in-teradata)
  - [Importance of using Teradata](#q2-importance-of-using-teradata)
  - [Caching in Teradata](#q3-caching-in-teradata)
  - [Teradata OA topics: ETL, channel driver, RDBMS](#q4-teradata-oa-topics-etl-channel-driver-rdbms)
- [2026-11-14 · Unknown · FTE · Other round](#2026-11-14--unknown--fte--other-round)
  - [Teradata selection process](#q1-teradata-selection-process)
- [2026-09-28 · IIT BHU · FTE](#2026-09-28--iit-bhu--fte)
  - [Standard knapsack DP (sum of power of subsequences)](#q1-standard-knapsack-dp-sum-of-power-of-subsequences)
  - [Minimum Jumps to Reach End via Prime Teleportation](#q2-minimum-jumps-to-reach-end-via-prime-teleportation)
  - [Minimum Cost to Hire K Workers](#q3-minimum-cost-to-hire-k-workers)

</details>

---

## 2026-12-01 · Unknown · Unknown

### Q1. Teradata OA pattern: 3 coding questions

Per 4 shared experiences, the OA is 3 coding questions, mostly LeetCode medium-hard. Common DSA topics: array, binary search, string, greedy.

The actual questions are not given.

<sub>Topics: OA Format, Arrays, Binary Search · Source: [chat, 1 Dec](../archive/teradata-oa/2026-12.jsonl#L2)</sub>

## 2026-12-01 · Unknown · Unknown · Interview

### Q1. Teradata technical interview topics

From 4 shared experiences: 2 technical rounds with DSA + OS, DBMS, projects, sometimes LLD. Common DSA topics: array, binary search, string, greedy.

The actual questions are not given.

<sub>Topics: OS/DBMS/CN MCQ, OOP, Arrays · Source: [chat, 1 Dec](../archive/teradata-oa/2026-12.jsonl#L2)</sub>

## 2026-11-15 · Unknown · FTE · Other round

### Q1. Explain channel driver in Teradata

Explain channel driver.

Answer given: a channel driver acts as a means of communication between PEs (Parsing Engines) and the applications that run on channels connected to clients. The Teradata Gateway acts much the same way, as a conduit between the Parse Engine and applications connected to network clients.

<sub>Topics: OS/DBMS/CN MCQ · Source: [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L23), [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L24)</sub>

### Q2. Importance of using Teradata

What is the importance of using Teradata?

Answer given: handles very large data volumes (50+ petabytes), integrates with BI tools, supports OLAP, offers full data warehousing services, supports SQL, and is based on Massive Parallel Processing (MPP).

<sub>Topics: OS/DBMS/CN MCQ · Source: [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L23), [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L24)</sub>

### Q3. Caching in Teradata

What do you mean by caching in Teradata?

Answer given: caching stores frequently used data in cache memory so it can be retrieved directly instead of being regenerated. (The message was cut off.)

<sub>Topics: OS/DBMS/CN MCQ · Source: [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L23), [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L24)</sub>

### Q4. Teradata OA topics: ETL, channel driver, RDBMS

Poster says Teradata-related questions include ETL, channel driver and RDBMS principles.

<sub>Topics: OS/DBMS/CN MCQ, OA Format · Source: [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L23), [chat, 15 Nov](../archive/squarepoint-oa/2026-11.jsonl#L24)</sub>

## 2026-11-14 · Unknown · FTE · Other round

### Q1. Teradata selection process

Teradata came for both BTech and MTech. They asked LeetCode medium questions, and some candidates got different questions. Advice: do all typical LC mediums first.

<sub>Topics: OA Format · Source: [chat, 14 Nov](../archive/inter-iit/2026-11.jsonl#L805)</sub>

## 2026-09-28 · IIT BHU · FTE

### Q1. Standard knapsack DP (sum of power of subsequences)

Standard knapsack DP question. The poster later identified it as LeetCode 3082, Find the Sum of the Power of All Subsequences.

The full statement was not shared.

<sub>Topics: DP · Similar: [LeetCode 3082. Find the Sum of the Power of All Subsequences](https://leetcode.com/problems/find-the-sum-of-the-power-of-all-subsequences/) (Hard) · Source: [chat, 28 Sep](../archive/teradata-oa/2026-09.jsonl#L29), [chat, 28 Sep](../archive/teradata-oa/2026-09.jsonl#L30), [chat, 28 Sep](../archive/teradata-oa/2026-09.jsonl#L31), [chat, 28 Sep](../archive/teradata-oa/2026-09.jsonl#L32), [chat, 28 Sep](../archive/teradata-oa/2026-09.jsonl#L33)</sub>

### Q2. Minimum Jumps to Reach End via Prime Teleportation

(LeetCode 3629) You are given an integer array nums of length n. You start at index 0 and your goal is to reach index n - 1. From any index i you may do one of these operations:  
- Adjacent step: jump to index i + 1 or i - 1, if that index is within bounds.  
- Prime teleportation: if nums[i] is a prime number p, you may jump instantly to any index j != i such that nums[j] % p == 0.  
Return the minimum number of jumps needed to reach index n - 1.

Example 1: nums = [1,2,4,6] -> 2 (step 0->1, nums[1]=2 is prime, teleport to index 3 since 6 % 2 == 0).  
Example 2: nums = [2,3,4,7,9] -> 2 (step 0->1, nums[1]=3 is prime, teleport to index 4 since 9 % 3 == 0).  
Example 3: nums = [4,6,5,8] -> 3 (no useful teleport, so take adjacent steps 0->1->2->3).

Constraints: 1 &lt;= n == nums.length &lt;= 10^5, 1 &lt;= nums[i] &lt;= 10^6.  
Link: https://leetcode.com/problems/minimum-jumps-to-reach-end-via-prime-teleportation/

<sub>Topics: Graphs, Math · Similar: [LeetCode 3629. Minimum Jumps to Reach End via Prime Teleportation](https://leetcode.com/problems/minimum-jumps-to-reach-end-via-prime-teleportation/) (Medium) · Source: [chat, 28 Sep](../archive/inter-iit/2026-09.jsonl#L9), [chat, 28 Sep](../archive/inter-nit/2026-09.jsonl#L177), [chat, 28 Sep](../archive/inter-nit/2026-09.jsonl#L80) · Also asked at: IIT BHU (2026-09-28)</sub>

### Q3. Minimum Cost to Hire K Workers

(LeetCode 857) There are n workers. You are given two integer arrays quality and wage, where quality[i] is the quality of the i-th worker and wage[i] is that worker's minimum wage expectation. You want to hire exactly k workers to form a paid group. When you hire a group of k workers, you must pay them by these rules:  
1. Each worker in the group is paid in proportion to their quality compared with the other workers in the group.  
2. Each worker in the group must be paid at least their minimum wage expectation.  
Given k, return the least amount of money needed to form a paid group that meets these conditions. Answers within 10^-5 of the actual answer are accepted.

Example 1: quality = [10,20,5], wage = [70,50,30], k = 2 -> 105.00000 (pay 70 to worker 0 and 35 to worker 2).  
Example 2: quality = [3,1,10,10,1], wage = [4,8,2,2,7], k = 3 -> 30.66667 (pay 4 to worker 0 and 13.33333 each to workers 2 and 3).

Constraints: n == quality.length == wage.length, 1 &lt;= k &lt;= n &lt;= 10^4, 1 &lt;= quality[i], wage[i] &lt;= 10^4.  
Link: https://leetcode.com/problems/minimum-cost-to-hire-k-workers/

<sub>Topics: Heaps, Greedy, Sorting · Similar: [LeetCode 857. Minimum Cost to Hire K Workers](https://leetcode.com/problems/minimum-cost-to-hire-k-workers/) (Hard) · Source: [chat, 28 Sep](../archive/inter-iit/2026-09.jsonl#L9), [chat, 28 Sep](../archive/inter-nit/2026-09.jsonl#L177), [chat, 28 Sep](../archive/inter-nit/2026-09.jsonl#L80) · Also asked at: IIT BHU (2026-09-28)</sub>
