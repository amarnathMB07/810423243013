import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);

        String password = sc.nextLine();

        boolean hasUppercase = false;
        boolean hasLowercase = false;
        boolean hasDigit = false;
        boolean hasSpecial = false;

        for (char ch : password.toCharArray()) {
            if (Character.isUpperCase(ch)) {
                hasUppercase = true;
            } else if (Character.isLowerCase(ch)) {
                hasLowercase = true;
            } else if (Character.isDigit(ch)) {
                hasDigit = true;
            } else {
                hasSpecial = true;
            }
        }

        int length = password.length();

        int requirementsMet = 0;

        if (length >= 8) requirementsMet++;
        if (hasUppercase) requirementsMet++;
        if (hasLowercase) requirementsMet++;
        if (hasDigit) requirementsMet++;
        if (hasSpecial) requirementsMet++;

        if (requirementsMet == 5) {
            System.out.println("Strong");
        } else if (requirementsMet >= 3) {
            System.out.println("Moderate");
        } else {
            System.out.println("Weak");
        }

        sc.close();
    }
}