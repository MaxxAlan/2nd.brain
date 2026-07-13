<!-- Slide number: 1 -->

![](Picture5.jpg)

### Notes:

<!-- Slide number: 2 -->

![](Picture5.jpg)

<!-- Slide number: 3 -->
# 3-1 Discrete Random Variables

![](Picture5.jpg)

![](Picture6.jpg)

### Notes:

<!-- Slide number: 4 -->

![A picture containing text, handwriting, child art, ink Description automatically generated](Picture4.jpg)

### Notes:
Outcome not event

<!-- Slide number: 5 -->
# 3-1 Discrete Random Variables

Note: More than one random variable can be defined on a sample space.

Example: Roll the dice 2 times.
r.v X is the total score of the dice.

r.v Y is the number of times the dice come to aneven number
r.v Z is the number of times the red dice.
r.v W is the number of times the dice number 4.

### Notes:
X: Điểm có thể có là X={2,3,4,…,12}
Y: Số lần mặt chẵn là Y={0,1,2}

<!-- Slide number: 6 -->
# 3-1 Discrete Random Variables

Example 3-1

![](Picture8.jpg)

### Notes:
External: ben ngoai

<!-- Slide number: 7 -->
# 3-1 Discrete Random Variables
Example 3-2

A semiconductor manufacturing process, two wafers from a lot are tested. Each wafer is classified as pass or fail. Assume that the probability that a wafer pass the test is 0.8 and that wafers are independent. The sample space for the experiment and associated probabilities are shown in Table 3_1.
For example, because of the independence, the probability of the outcome that the first wafer tested passes and the second wafer tested fails, denoted as PF, is: P(PF) = 0.8x0.2=0.16
| Outcome |  |  |  |
| --- | --- | --- | --- |
| Wafer 1 | Wafer 2 | Probability | X |
| Pass | Pass | 0.64 | 2 |
| Fail | Pass | 0.16 | 1 |
| Pass | Fail | 0.16 | 1 |
| Fail | Fail | 0.04 | 0 |
Table 3_1
Wafer Tests

### Notes:
External: ben ngoai

<!-- Slide number: 8 -->
# 3-2 Probability Distributions and Probability Mass Functions

	The probability distribution of a random variable X is a description of the probabilities associated with the possible values of X.

   For a discrete random variable, the distribution is often specified by just a list of the possible values along with the probability of each. In some cases, it is convenient to express the probability in terms of a formula.

### Notes:
Phân phối xác suất của một bnn X là một mô tả xác suất liên quan đến các giá trị có thể có của X.
Đối với một biến ngẫu nhiên rời rạc, phân phối thường được chỉ định bởi một danh sách các giá trị có thể có cùng với xác suất của từng giá trị.
Trong một số trường hợp, nó thuận tiện để biểu thị xác suất theo công thức.

<!-- Slide number: 9 -->
# 3-2 Probability Distributions and Probability Mass Functions

Definition

![](Picture10.jpg)

<!-- Slide number: 10 -->
# 3-2 Probability Distributions and Probability Mass Functions

Example 3 – 4 : Digital Channel
There is a chance that a bit transmitted through a digital transmission channel is received in error. Let X equal the number of bits in error in the next four bits transmitted. The possible values for X are {0,1,2,3,4}. Suppose that:
P(X=0) = 0.6561;	P(X=1) = 0.2916;	P(X=2) = 0.0486
P(X=3) = 0.0036;	P(X=4) = 0.0001.
The probability distribution of X is specified by the possible values along with the probability of each.

### Notes:
Phân phối xác suất của X được chỉ định bởi các giá trị có thể có cùng với xác suất của từng giá trị.

<!-- Slide number: 11 -->
# 3-2 Probability Distributions and Probability Mass Functions

![](Picture7.jpg)
Figure 3-1 Probability distribution for bits in error.

<!-- Slide number: 12 -->

![](ContentPlaceholder4.jpg)

<!-- Slide number: 13 -->
# 3-3 Cumulative Distribution Functions

Example 3_6 Digital Channel
In example 3_4, we might be interested in the probability of three or fewer bits being in error. This question can be expressed as P(X<=3).
The event that {X<=3} is the union of the events {X=0}, {X=1}, {X=2} and {X=3}. These events are mutually exclusive. Therefore,

<!-- Slide number: 14 -->
# 3-3 Cumulative Distribution Functions

Definition

![](Picture11.jpg)

<!-- Slide number: 15 -->
# 3-3 Cumulative Distribution Functions

Example 3_7  Cumulative Distribution Function
Determine the probability mass function of X from the following cumulative distribution function:

<!-- Slide number: 16 -->
# 3-3 Cumulative Distribution Functions

![C:\Documents and Settings\Steveo\Desktop\Workkkkkk\JPEGS\ch03\f03_03.jpg](Picture2.jpg)

<!-- Slide number: 17 -->
# 3-3 Cumulative Distribution Functions

The probability mass function at each point is the change in the cumulative distribution function at the point. Therefore,

<!-- Slide number: 18 -->
Example 3-8

![](Picture4.jpg)

<!-- Slide number: 19 -->
Example 3-8

![](Picture6.jpg)
Figure 3-4 Cumulative distribution function for Example 3-8.

<!-- Slide number: 20 -->

![](ContentPlaceholder3.jpg)

<!-- Slide number: 21 -->
# 3-4 Mean and Variance of a Discrete Random Variable

Definition

![](Picture1032.jpg)

### Notes:
Mean : trung bình theo xác suất
E(X)=giá trị x xác suất
E(X Bình) = giá trị Bình x xác suất

Variance: Phương sai là trung bình (kỳ vọng) của sai lệch bình phương

<!-- Slide number: 22 -->
# 3-4 Mean and Variance of a Discrete Random Variable

![](Picture8.jpg)
Figure 3-5 A probability distribution can be viewed as a loading with the mean equal to the balance point.  Parts (a) and (b) illustrate equal means, but Part (a) illustrates a larger variance.

### Notes:

<!-- Slide number: 23 -->
# 3-4 Mean and Variance of a Discrete Random Variable

![](Picture7.jpg)
Figure 3-6 The probability distribution illustrated in Parts (a) and (b) differ even though they have equal means and equal variances.

<!-- Slide number: 24 -->
Example 3-11

![](Picture9.jpg)

<!-- Slide number: 25 -->
# 3-4 Mean and Variance of a Discrete Random Variable

Expected Value of a Function of a Discrete Random Variable

![](Picture7.jpg)

<!-- Slide number: 26 -->
# 3-4 Mean and Variance of a Discrete Random Variable

Example 3 – 12

Let X be the number of bits in error in the next four bits transmitted. What is the expected value of the square of the number of bits in error?
Now, h(X)=X2 . Therefore,

<!-- Slide number: 27 -->

![](Picture2.jpg)

### Notes:

<!-- Slide number: 28 -->

![](Picture2.jpg)

### Notes:

<!-- Slide number: 29 -->

![](Picture2.jpg)

### Notes:

<!-- Slide number: 30 -->

![](Picture5.jpg)

<!-- Slide number: 31 -->
# 3-5 Discrete Uniform Distribution

Definition

![](Picture7.jpg)

### Notes:
Đi vào từng loại biến nn rời rạc

DUD: phân phối đều

Vd: tung xí ngầu, đồng xu

<!-- Slide number: 32 -->
# 3-5 Discrete Uniform Distribution

Example 3-13

![](Picture7.jpg)

<!-- Slide number: 33 -->
# 3-5 Discrete Uniform Distribution

![](Picture8.jpg)
Figure 3-7 Probability mass function for a discrete uniform random variable.

<!-- Slide number: 34 -->
# 3-5 Discrete Uniform Distribution

Mean and Variance

![](Picture7.jpg)

### Notes:
Consecutive: liên tiếp

<!-- Slide number: 35 -->
# 3-5 Discrete Uniform Distribution

Example 3 – 14
	Let the random variable X denote the number of the voice lines that are in use at a particular time. Assume that X is a discrete uniform random variable with a range of 0 to 48. Then,

### Notes:
Consecutive: liên tiếp

<!-- Slide number: 36 -->

![](ContentPlaceholder3.jpg)

<!-- Slide number: 37 -->
# 3-6 Binomial Distribution

Random experiments and random variables

![](Picture10.jpg)

### Notes:
Thế nào là 1 biến nn Binomial

<!-- Slide number: 38 -->
# 3-6 Binomial Distribution

Random experiments and random variables

![](Picture7.jpg)

<!-- Slide number: 39 -->
# 3-6 Binomial Distribution
Definition

![](Picture8.jpg)

<!-- Slide number: 40 -->
# 3-6 Binomial Distribution

![](Picture9.jpg)

Figure 3-8 Binomial distributions for selected values of n and p.

<!-- Slide number: 41 -->
# 3-6 Binomial Distribution
Example 3-18

![](Picture1.jpg)

![](Picture2.jpg)

![](Picture4.jpg)

### Notes:

<!-- Slide number: 42 -->
# 3-6 Binomial Distribution

![](Picture1.jpg)

![](Picture2.jpg)

<!-- Slide number: 43 -->
# 3-6 Binomial Distribution

Example 3-18

![](Picture1.jpg)

![](Picture9.jpg)

<!-- Slide number: 44 -->
# 3-6 Binomial Distribution

Mean and Variance

![](Picture9.jpg)

<!-- Slide number: 45 -->
# 3-6 Binomial Distribution

Example 3-19

![](Picture9.jpg)

<!-- Slide number: 46 -->
# 3-6 Binomial Distribution

![](Picture3.jpg)

<!-- Slide number: 47 -->
# 3-7 Geometric and Negative Binomial Distributions

Example 3-20

![](Picture8.jpg)

<!-- Slide number: 48 -->
# 3-7 Geometric and Negative Binomial Distributions

Definition

![](Picture9.jpg)

<!-- Slide number: 49 -->
# 3-7 Geometric and Negative Binomial Distributions

3-7.1 Geometric Distribution
Example 3-21

![](Picture8.jpg)

<!-- Slide number: 50 -->
# 3-7 Geometric and Negative Binomial Distributions

Definition

![](Picture8.jpg)

<!-- Slide number: 51 -->
# 3-7 Geometric and Negative Binomial Distributions

3-7.2 Negative Binomial Distribution

![](Picture9.jpg)

![](Picture11.jpg)

### Notes:
NB: n không biết, biết đến khi r thành công. x>= r
B: biết n

Thế r=1 thì ra dạng Phân phối hình học

<!-- Slide number: 52 -->
# 3-7 Geometric and Negative Binomial Distributions

![](Picture11.jpg)
Figure 3-10. Negative binomial distributions for selected values of the parameters r and p.

### Notes:

<!-- Slide number: 53 -->
# 3-7 Geometric and Negative Binomial Distributions

![](Picture9.jpg)
Figure 3-11. Negative binomial random variable represented as a sum of geometric random variables.

<!-- Slide number: 54 -->
# 3-7 Geometric and Negative Binomial Distributions

3-7.2 Negative Binomial Distribution

![](Picture10.jpg)

<!-- Slide number: 55 -->
# 3-7 Geometric and Negative Binomial Distributions

Example 3-25

![](Picture8.jpg)

<!-- Slide number: 56 -->
# 3-7 Geometric and Negative Binomial Distributions

Example 3-25

![](Picture8.jpg)

<!-- Slide number: 57 -->
# 3-8.  Hypergeometric Distribution
Definition

![](Picture9.jpg)

<!-- Slide number: 58 -->
# 3-8.  Hypergeometric Distribution

![](Picture10.jpg)

Figure 3-12. Hypergeometric distributions for selected values of parameters N, K, and n.

<!-- Slide number: 59 -->
# 3-8.  Hypergeometric Distribution

Example 3-27

![](Picture8.jpg)

### Notes:

<!-- Slide number: 60 -->
# 3-8.  Hypergeometric Distribution

Example 3-27

![](Picture9.jpg)

<!-- Slide number: 61 -->
# 3-8.  Hypergeometric Distribution

Example 3-27

![](Picture1.jpg)

![](Picture9.jpg)

<!-- Slide number: 62 -->
# 3-8.  Hypergeometric Distribution

Example 3-27

![](Picture2.jpg)

![](Picture8.jpg)

<!-- Slide number: 63 -->
# 3-8.  Hypergeometric Distribution

Mean and Variance

![](Picture10.jpg)

![](Picture9.jpg)

<!-- Slide number: 64 -->
# 3-8.  Hypergeometric Distribution

Finite Population Correction Factor

![](Picture10.jpg)

### Notes:
Hệ số điều chỉnh mẫu hữu hạn

<!-- Slide number: 65 -->
# 3-8.  Hypergeometric Distribution

![](Picture10.jpg)

Figure 3-13. Comparison of hypergeometric and binomial distributions.

<!-- Slide number: 66 -->
# 3-8.  Hypergeometric Distribution

Example: A deck of 52 cards, draw 13 cards, calculate the probability of having 5 Diamonds, 10 Diamonds, 13 Diamonds.

### Notes:
https://homepage.divms.uiowa.edu/~mbognar

<!-- Slide number: 67 -->
3-9. Poisson Distribution
The number of cars passing by a point on the road in a given period of time.
The number of incorrect typographical errors when typing a page.
Number of phone calls at a telephone station per minute.
Number of hits to a web server per minute.
Number of times animals are killed by vehicles per unit length of a road.
The number of mutations that occur in a piece of DNA after exposure to a dose of radiation..
Number of pine trees per unit area of ​​mixed forest.
The number of stars in a volume of space.
The number of soldiers killed by kicking horses each year per team of Prussian cavalry. This example is well known in Ladislaus Josephovich Bortkiewicz's book (1868–1931).

<!-- Slide number: 68 -->
# 3-9. Poisson Distribution

Definition

![](Picture9.jpg)

### Notes:
Nhà toán học người Pháp Siméon Denis Poisson

Phân phối Poisson (phân phối Poa-dông) là một phân phối xác suất rời rạc.
Nó khác với các phân phối xác suất rời rạc khác ở chỗ thông tin cho biết không phải là xác suất để một sự kiện (event) xảy ra (thành công) trong một lần thử như trong phân phối Bernoulli, hay là số lần mà sự kiện đó xảy ra trong n lần thử như trong phân phối nhị thức, mà chính là trung bình số lần xảy ra thành công của một sự kiện trong một khoảng thời gian nhất định. Giá trị trung bình này được gọi là lamda.

<!-- Slide number: 69 -->
# 3-9. Poisson Distribution

![A math problem with square and square numbers](Picture2.jpg)

### Notes:

<!-- Slide number: 70 -->
Trung bình số lần xảy ra thành công của các sự kiện trong một khoảng nhất định
(chiều dài, thể tích, thời gian,…).

Giá trị trung bình này được gọi là lamda.

<!-- Slide number: 71 -->
It is important to use consistent units in the calculation of probabilities, means, and variances involving Poisson random variables.
 average number of flaws per millimeter of wire is 3.4, then the
 average number of flaws in 10 millimeters of wire is 34, and the
 average number of flaws in 100 millimeters of wire is 340.

<!-- Slide number: 72 -->
# 3-9. Poisson Distribution

Mean and Variance

![](Picture9.jpg)

<!-- Slide number: 73 -->
# 3-9. Poisson Distribution

Example 3-33

![](Picture2.jpg)

![](Picture4.jpg)

![](Picture6.jpg)

### Notes:
Nhiễm bẩn: Contamination

<!-- Slide number: 74 -->
# 3-9. Poisson Distribution

Example 3-33

![](Picture8.jpg)

<!-- Slide number: 75 -->

![](Picture3.jpg)

![](Picture4.jpg)

<!-- Slide number: 76 -->

![](Picture9.jpg)