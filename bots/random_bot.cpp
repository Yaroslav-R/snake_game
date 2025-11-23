// bots/random_bot.cpp
#include <bits/stdc++.h>
using namespace std;

const int SZ = 30;
int field[SZ][SZ];
char moves[] = "ULRD";

int main() {
    srand(time(0));
    while (true) {
        for (int i = 0; i < SZ; i++)
            for (int j = 0; j < SZ; j++)
                scanf("%d", &field[i][j]);

        char dummy[100];
        fgets(dummy, sizeof(dummy), stdin);
        if (strlen(dummy) <= 1) fgets(dummy, sizeof(dummy), stdin);

        printf("%c\n\n", moves[rand() % 4]);
        fflush(stdout);
    }
}