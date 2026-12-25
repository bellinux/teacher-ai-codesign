# Ordinal mixed models (CLMM) of the rubric ratings, with the clmm function of the R package "ordinal".
# rating ~ condition + (1 | rater) + (1 | activity), human groups as reference.
# Run in the folder "notebook":  Rscript clmm.R      Packages: install.packages("ordinal")
library(ordinal)

d <- read.csv("../data/expert_ratings.csv", check.names = FALSE)
d$condition <- relevel(factor(d$condition), ref = "Human-Human")
d$rater <- factor(d$rater)
d$activity <- factor(d$activity)

fit <- function(criteria) {
  # one row for each rating; the two criteria of a dimension are pooled
  long <- do.call(rbind, lapply(criteria, function(k)
    data.frame(d[c("condition", "rater", "activity")], rating = d[[as.character(k)]])))
  long <- long[!is.na(long$rating), ]
  long$rating <- ordered(long$rating)          # three ratings of 0 are kept as the lowest category
  m <- clmm(rating ~ condition + (1 | rater) + (1 | activity), data = long, link = "logit", Hess = TRUE)
  # the three comparisons; the last one is the difference between the two assistants
  scaffolded <- "conditionScaffolded AI"; rag <- "conditionRAG AI"
  b <- coef(m)[c(scaffolded, rag)]
  V <- vcov(m)[c(scaffolded, rag), c(scaffolded, rag)]
  K <- rbind("Scaffolded vs Human" = c(1, 0), "RAG vs Human" = c(0, 1), "RAG vs Scaffolded" = c(-1, 1))
  est <- drop(K %*% b); se <- sqrt(diag(K %*% V %*% t(K))); z <- qnorm(.975)
  data.frame(OR = exp(est), low = exp(est - z * se), high = exp(est + z * se), p = 2 * pnorm(-abs(est / se)))
}

models <- list("Pedagogical Quality" = 1:2, "Promotion of CT" = 3:4, "Technical Feasibility" = 5:6, "Creativity & Connection" = 7:8,
               "1" = 1, "2" = 2, "3" = 3, "4" = 4, "5" = 5, "6" = 6, "7" = 7, "8" = 8)
for (name in names(models)) { cat("\n", name, "\n"); print(round(fit(models[[name]]), 4)) }
